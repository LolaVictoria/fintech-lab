import asyncio, random, time, uuid
from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

TIMEOUT = 5  # seconds before a pending transfer needs review

balances = {"A": 2000, "B": 0}
transfers = {}   # id -> details and status
keys = {}        # idempotency key -> transfer id
lock = asyncio.Lock()

async def watcher():
    while True:
        await asyncio.sleep(1)
        async with lock:
            for t in transfers.values():
                if t["status"] == "pending" and time.time() - t["created_at"] > TIMEOUT:
                    t["status"] = "needs_review"

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(watcher())
    yield
    task.cancel()

app = FastAPI(lifespan=lifespan)

class Transfer(BaseModel):
    sender: str = Field(alias="from")
    to: str
    amount: int = Field(gt=0)

async def fake_bank(tid):
    await asyncio.sleep(random.uniform(2, 8))
    async with lock:
        t = transfers[tid]
        t["late"] = t["status"] == "needs_review"  # answered after the timeout
        if random.random() < 0.7:
            balances[t["to"]] += t["amount"]
            t["status"] = "received"
        else:
            balances[t["from"]] += t["amount"]
            t["status"] = "reversed"

@app.post("/transfer")
async def transfer(t: Transfer, tasks: BackgroundTasks,
                   idempotency_key: str = Header()):
    details = {"from": t.sender, "to": t.to, "amount": t.amount}
    async with lock:
        if idempotency_key in keys:
            old = transfers[keys[idempotency_key]]
            if any(old[k] != v for k, v in details.items()):
                raise HTTPException(409, "key reused with different details")
            return old
        if t.sender not in balances or t.to not in balances:
            raise HTTPException(404, "unknown wallet")
        if balances[t.sender] < t.amount:
            raise HTTPException(400, "insufficient funds")
        balances[t.sender] -= t.amount
        tid = str(uuid.uuid4())
        transfers[tid] = {"id": tid, **details, "status": "pending",
                          "created_at": time.time()}
        keys[idempotency_key] = tid
    tasks.add_task(fake_bank, tid)
    return transfers[tid]

@app.get("/transfers/{tid}")
async def get_transfer(tid: str):
    t = transfers.get(tid)
    if not t:
        raise HTTPException(404, "transfer not found")
    amt = f"₦{t['amount']:,}"
    holder = {"pending": "bank (in transit)", "needs_review": "bank (delayed)",
              "received": "receiver", "reversed": "sender"}[t["status"]]
    sender_msg = {
        "pending": f"Your {amt} is on its way. Please don't pay again.",
        "needs_review": f"The bank is slower than usual. Your {amt} is safe and being checked. Don't pay again.",
        "received": f"Your {amt} was delivered.",
        "reversed": f"The transfer failed. {amt} is back in your wallet.",
    }[t["status"]]
    receiver_msg = {
        "pending": f"A payment of {amt} is on its way. Don't release the goods yet.",
        "needs_review": f"The {amt} payment isn't confirmed yet. Please wait before releasing the goods.",
        "received": f"You received {amt}. It's safe to release the goods.",
        "reversed": "The payment failed. You were not paid.",
    }[t["status"]]
    age = time.time() - t["created_at"]
    return {
        "id": t["id"],
        "status": t["status"],
        "money_is_with": holder,
        "seconds_until_review": max(0, round(TIMEOUT - age)) if t["status"] == "pending" else None,
        "message_for_sender": sender_msg,
        "message_for_receiver": receiver_msg,
    }

@app.get("/transfers")
async def get_transfers():
    return list(transfers.values())

@app.get("/balances")
async def get_balances():
    held = sum(t["amount"] for t in transfers.values()
               if t["status"] in ("pending", "needs_review"))
    return {**balances, "in_transit": held}
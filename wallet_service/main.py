import asyncio
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()
balances = {"A": 2000, "B": 0}
lock = asyncio.Lock()

class Transfer(BaseModel):
    sender: str = Field(alias="from")
    to: str
    amount: int = Field(gt=0)

@app.post("/transfer")
async def transfer(t: Transfer):
    if t.sender not in balances or t.to not in balances:
        raise HTTPException(404, "unknown wallet")
    async with lock:
        if balances[t.sender] < t.amount:
            raise HTTPException(400, "insufficient funds")
        await asyncio.sleep(0.1)  # pretend we're waiting for a bank
        balances[t.sender] -= t.amount
        balances[t.to] += t.amount
    return {"status": "success"}

@app.get("/balances")
async def get_balances():
    return balances
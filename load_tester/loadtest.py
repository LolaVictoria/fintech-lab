from os import times
import asyncio, time, uuid
import httpx

URL = "http://localhost:8000/transfer"  # your own test service
USERS = 10
SECONDS = 20

async def user(client, results, stop_at):
    while time.perf_counter() < stop_at:
        start = time.perf_counter()
        try:
            r = await client.post(
                URL,
                json={"from": "A", "to": "B", "amount": 500},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            )
            status = r.status_code
        except httpx.HTTPError:
            status = "failed"
        results.append((time.perf_counter() - start, status))

async def main():
    results = []
    began = time.perf_counter()
    limits = httpx.Limits(max_connections=USERS)
    async with httpx.AsyncClient(timeout=5, limits=limits) as client:
        stop_at = began + SECONDS
        await asyncio.gather(*(user(client, results, stop_at) for _ in range(USERS)))
    took = time.perf_counter() - began

    times = sorted(t for t, _ in results)
    errors = sum(1 for _, s in results if s == "failed" or s >= 400)
    pct = lambda p: times[min(int(len(times) * p), len(times) - 1)] * 1000

    print(f"Requests:     {len(results)}")
    print(f"Per second:   {len(results) / took:.1f}")
    print(f"Errors:       {errors}")
    print(f"Average (ms): {sum(times) / len(times) * 1000:.0f}")
    print(f"p95 (ms):     {pct(0.95):.0f}")
    print(f"p99 (ms):     {pct(0.99):.0f}")
    print("Slowest 5 (ms):", [int(t * 1000) for t in times[-5:]])

asyncio.run(main())

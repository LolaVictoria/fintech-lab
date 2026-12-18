import httpx

url = "http://127.0.0.1:8000/transfer"
body = {"from": "A", "to": "B", "amount": 500}
key = {"Idempotency-Key": "pay-001"}

r1 = httpx.post(url, json=body, headers=key)
r2 = httpx.post(url, json=body, headers=key)
r3 = httpx.post(url, json={**body, "amount": 900}, headers=key)

print("First:      ", r1.status_code, r1.json()["id"])
print("Repeat:     ", r2.status_code, r2.json()["id"])
print("Changed amt:", r3.status_code, r3.json())
print("Balances:   ", httpx.get("http://127.0.0.1:8000/balances").json())
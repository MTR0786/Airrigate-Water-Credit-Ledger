
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

print("\n========== AUDIT VERIFICATION ==========")
response = client.get("/audit/verify")
print("Status:", response.status_code)
print(response.json())

print("\n========== BATCH DETAILS ==========")
for batch_id in ["B-2026-001", "B-2026-002", "B-2026-003"]:
    response = client.get(f"/batches/{batch_id}")
    print(batch_id, response.status_code, response.json())

print("\n========== FINAL ACCOUNT BALANCES ==========")
for account_id in [
    "PRJ-GREEN-ACRES",
    "PRJ-HILL-ORCHARD",
    "BUY-AQUAFOODS",
    "BUY-RIVERTEX",
    "BUY-NORTHMILL"
]:
    response = client.get(f"/accounts/{account_id}/balances")
    print(account_id, response.status_code, response.json())

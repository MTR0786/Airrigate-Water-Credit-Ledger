
import pytest
from fastapi.testclient import TestClient
from app.main import app
import uuid
from concurrent.futures import ThreadPoolExecutor

client = TestClient(app)


def test_home():
    response = client.get("/")
    assert response.status_code == 200

def test_create_account():
    unique_id = f"PYTEST-BUYER-{uuid.uuid4().hex[:8]}"

    response = client.post(
        "/accounts",
        json={
            "id": unique_id,
            "name": "Pytest Buyer",
            "type": "buyer"
        }
    )

    assert response.status_code == 201
    assert response.json()["id"] == unique_id


def test_duplicate_account():
    client.post(
        "/accounts",
        json={
            "id": "PYTEST-BUYER-002",
            "name": "Pytest Buyer",
            "type": "buyer"
        }
    )

    response = client.post(
        "/accounts",
        json={
            "id": "PYTEST-BUYER-002",
            "name": "Pytest Buyer",
            "type": "buyer"
        }
    )
    assert response.status_code == 409
    assert response.json()["error"] == "account_exists"


def test_invalid_quantity():
    response = client.post(
        "/batches",
        headers={"Idempotency-Key": "pytest-invalid-quantity"},
        json={
            "id": "PYTEST-BATCH-001",
            "project_account_id": "PRJ-GREEN-ACRES",
            "vintage": 2026,
            "quantity": 0
        }
    )
    assert response.status_code == 422
    assert response.json()["error"] == "invalid_quantity"


def test_audit():
    response = client.get("/audit/verify")
    assert response.status_code == 200
    assert response.json()["ok"] is True



def test_batch_idempotency():
    client.post(
        "/accounts",
        json={
            "id": "PYTEST-PROJECT-001",
            "name": "Pytest Project",
            "type": "project"
        }
    )

    payload = {
        "id": "PYTEST-BATCH-IDEM-001",
        "project_account_id": "PYTEST-PROJECT-001",
        "vintage": 2026,
        "quantity": 100
    }

    headers = {"Idempotency-Key": "pytest-batch-idem-001"}

    first = client.post("/batches", json=payload, headers=headers)
    second = client.post("/batches", json=payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json() == second.json()

    changed_payload = {
        **payload,
        "quantity": 150
    }

    third = client.post(
        "/batches",
        json=changed_payload,
        headers=headers
    )

    assert third.status_code == 409
    assert third.json()["error"] == "idempotency_key_reused"



def test_transfer_and_retirement_flow():
    suffix = uuid.uuid4().hex[:8]

    project_id = f"PYTEST-PROJECT-{suffix}"
    buyer_id = f"PYTEST-BUYER-A-{suffix}"
    batch_id = f"PYTEST-BATCH-{suffix}"

    # Create project account
    project = client.post(
        "/accounts",
        json={
            "id": project_id,
            "name": "Pytest Project",
            "type": "project"
        }
    )
    assert project.status_code == 201

    # Create buyer account
    buyer = client.post(
        "/accounts",
        json={
            "id": buyer_id,
            "name": "Pytest Buyer",
            "type": "buyer"
        }
    )
    assert buyer.status_code == 201

    # Issue 100 credits
    batch = client.post(
        "/batches",
        headers={"Idempotency-Key": f"issue-{suffix}"},
        json={
            "id": batch_id,
            "project_account_id": project_id,
            "vintage": 2026,
            "quantity": 100
        }
    )
    assert batch.status_code == 201

    # Transfer 40 credits to buyer
    transfer = client.post(
        "/transfers",
        headers={"Idempotency-Key": f"transfer-{suffix}"},
        json={
            "batch_id": batch_id,
            "from_account_id": project_id,
            "to_account_id": buyer_id,
            "quantity": 40
        }
    )
    assert transfer.status_code == 201

    # Retire 10 credits
    retirement = client.post(
        "/retirements",
        headers={"Idempotency-Key": f"retire-{suffix}"},
        json={
            "batch_id": batch_id,
            "account_id": buyer_id,
            "quantity": 10,
            "beneficiary": "Pytest Beneficiary"
        }
    )
    assert retirement.status_code == 201

    # Verify project balance
    project_balance = client.get(
        f"/accounts/{project_id}/balances"
    ).json()

    assert project_balance["balances"][0]["balance"] == 60

    # Verify buyer balance
    buyer_balance = client.get(
        f"/accounts/{buyer_id}/balances"
    ).json()

    assert buyer_balance["balances"][0]["balance"] == 30

    # Verify batch totals
    batch_details = client.get(f"/batches/{batch_id}").json()

    assert batch_details["quantity_issued"] == 100
    assert batch_details["outstanding"] == 90
    assert batch_details["retired"] == 10



def test_concurrent_transfers():
    suffix = uuid.uuid4().hex[:8]

    project_id = f"CONC-PROJECT-{suffix}"
    buyer_id = f"CONC-BUYER-{suffix}"
    batch_id = f"CONC-BATCH-{suffix}"

    # Create accounts
    project = client.post(
        "/accounts",
        json={
            "id": project_id,
            "name": "Concurrent Project",
            "type": "project"
        }
    )
    assert project.status_code == 201

    buyer = client.post(
        "/accounts",
        json={
            "id": buyer_id,
            "name": "Concurrent Buyer",
            "type": "buyer"
        }
    )
    assert buyer.status_code == 201

    # Issue 100 credits
    batch = client.post(
        "/batches",
        headers={"Idempotency-Key": f"conc-issue-{suffix}"},
        json={
            "id": batch_id,
            "project_account_id": project_id,
            "vintage": 2026,
            "quantity": 100
        }
    )
    assert batch.status_code == 201

    # Prepare 20 simultaneous transfers of 10 credits each
    def make_transfer(number):
        return client.post(
            "/transfers",
            headers={"Idempotency-Key": f"conc-transfer-{suffix}-{number}"},
            json={
                "batch_id": batch_id,
                "from_account_id": project_id,
                "to_account_id": buyer_id,
                "quantity": 10
            }
        )

    with ThreadPoolExecutor(max_workers=20) as executor:
        responses = list(executor.map(make_transfer, range(20)))

    successful = sum(r.status_code == 201 for r in responses)
    insufficient = sum(
        r.status_code == 409
        and r.json().get("error") == "insufficient_balance"
        for r in responses
    )

    assert successful == 10
    assert insufficient == 10

    # Verify final balances
    project_balance = client.get(
        f"/accounts/{project_id}/balances"
    ).json()

    buyer_balance = client.get(
        f"/accounts/{buyer_id}/balances"
    ).json()

    assert project_balance["balances"][0]["balance"] == 0
    assert buyer_balance["balances"][0]["balance"] == 100

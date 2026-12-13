
import hashlib
import json
import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.errors import APIError
from app.model import Account, Batch, Transaction, Entry
from app.schemas import BatchCreate


def create_batch(db: Session, data: BatchCreate, idempotency_key: str):

    if not idempotency_key:
        raise APIError(400, "missing_idempotency_key", "Idempotency-Key header is required")

    payload = {
        "type": "issue",
        "id": data.id,
        "project_account_id": data.project_account_id,
        "vintage": data.vintage,
        "quantity": data.quantity
    }

    request_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    request_hash = hashlib.sha256(request_json.encode()).hexdigest()

    # Check whether this request was already processed
    previous_request = db.scalar(
        select(Transaction).where(
            Transaction.idempotency_key == idempotency_key
        )
    )

    if previous_request:
        if previous_request.type == "issue" and previous_request.request_hash == request_hash:
            return db.get(Batch, previous_request.batch_id)

        raise APIError(
            409,
            "idempotency_key_reused",
            "This Idempotency-Key was already used with a different request"
        )

    # Validate project account
    project = db.get(Account, data.project_account_id)

    if not project or project.id.startswith("SYS-"):
        raise APIError(404, "account_not_found", "Project account does not exist")

    if project.type != "project":
        raise APIError(422, "wrong_account_type", "Credits can only be issued to project accounts")

    # Check duplicate batch ID
    if db.get(Batch, data.id):
        raise APIError(409, "batch_exists", "Batch ID already exists")

    # Create internal system accounts if they do not exist
    for system_id, system_name in [
        ("SYS-ISSUANCE", "System Issuance"),
        ("SYS-RETIRED", "System Retired")
    ]:
        if not db.get(Account, system_id):
            db.add(Account(id=system_id, name=system_name, type="system"))

    db.flush()

    # Create batch
    batch = Batch(
        id=data.id,
        project_account_id=data.project_account_id,
        vintage=data.vintage,
        quantity_issued=data.quantity
    )
    db.add(batch)
    db.flush()

    
    # Lock the global audit chain before reading the previous hash
    db.execute(
        text("SELECT pg_advisory_xact_lock(20261213)")
    )

    # Find previous audit hash
    previous_transaction = db.scalar(
        select(Transaction).order_by(
            Transaction.created_at.desc(),
            Transaction.id.desc()
        ).limit(1)
    )

    zero_hash = "0" * 64
    prev_hash = previous_transaction.hash if previous_transaction else zero_hash

    # Create transaction ID
    transaction_id = str(uuid.uuid4())

    transaction_data = {
        "id": transaction_id,
        "type": "issue",
        "batch_id": data.id,
        "from_account_id": "SYS-ISSUANCE",
        "to_account_id": data.project_account_id,
        "quantity": data.quantity,
        "beneficiary": None
    }

    canonical_json = json.dumps(
        transaction_data,
        sort_keys=True,
        separators=(",", ":")
    )

    transaction_hash = hashlib.sha256(
        (prev_hash + canonical_json).encode()
    ).hexdigest()

    transaction = Transaction(
        **transaction_data,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        prev_hash=prev_hash,
        hash=transaction_hash
    )

    db.add(transaction)

    # Insert transaction first to satisfy foreign key
    db.flush()

    # Double-entry ledger
    db.add_all([
        Entry(
            transaction_id=transaction_id,
            account_id="SYS-ISSUANCE",
            batch_id=data.id,
            delta=-data.quantity
        ),
        Entry(
            transaction_id=transaction_id,
            account_id=data.project_account_id,
            batch_id=data.id,
            delta=data.quantity
        )
    ])

    db.commit()
    db.refresh(batch)

    return batch

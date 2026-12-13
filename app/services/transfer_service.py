
import hashlib
import json
import uuid

from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import APIError
from app.model import Account, Batch, Entry, Transaction
from app.schemas import TransferCreate


def create_transfer(
    db: Session,
    data: TransferCreate,
    idempotency_key: str | None
):
    # 1. Validate Idempotency-Key
    if not idempotency_key:
        raise APIError(
            400,
            "missing_idempotency_key",
            "Idempotency-Key header is required"
        )

    # 2. Generate request hash for idempotency
    request_data = {
        "type": "transfer",
        "batch_id": data.batch_id,
        "from_account_id": data.from_account_id,
        "to_account_id": data.to_account_id,
        "quantity": data.quantity
    }

    request_hash = hashlib.sha256(
        json.dumps(
            request_data,
            sort_keys=True,
            separators=(",", ":")
        ).encode()
    ).hexdigest()

    # 3. Check whether this request was already processed
    existing = db.scalar(
        select(Transaction).where(
            Transaction.idempotency_key == idempotency_key
        )
    )

    if existing:
        if existing.request_hash == request_hash:
            return existing

        raise APIError(
            409,
            "idempotency_key_reused",
            "This Idempotency-Key was already used with a different request"
        )

    # 4. Validate sender and receiver
    if data.from_account_id == data.to_account_id:
        raise APIError(
            422,
            "same_account",
            "Sender and receiver cannot be the same account"
        )

    if (
        data.from_account_id.upper().startswith("SYS-")
        or data.to_account_id.upper().startswith("SYS-")
    ):
        raise APIError(
            404,
            "account_not_found",
            "Account not found"
        )

    # 5. Check batch
    batch = db.get(Batch, data.batch_id)

    if not batch:
        raise APIError(
            404,
            "batch_not_found",
            "Batch not found"
        )

    # 6. Lock both accounts in a consistent order.
    # This helps prevent concurrent transfers from overspending.
    account_ids = sorted([
        data.from_account_id,
        data.to_account_id
    ])

    accounts = db.scalars(
        select(Account)
        .where(Account.id.in_(account_ids))
        .order_by(Account.id)
        .with_for_update()
    ).all()

    account_map = {account.id: account for account in accounts}

    sender = account_map.get(data.from_account_id)
    receiver = account_map.get(data.to_account_id)

    if not sender:
        raise APIError(404, "account_not_found", "Sender account not found")

    if not receiver:
        raise APIError(404, "account_not_found", "Receiver account not found")

    if sender.type not in ("project", "buyer"):
        raise APIError(
            422,
            "wrong_account_type",
            "Sender account type is not allowed"
        )

    if receiver.type != "buyer":
        raise APIError(
            422,
            "wrong_account_type",
            "Receiver must be a buyer account"
        )

    # 7. Calculate sender's balance for this batch
    balance = db.scalar(
        select(func.coalesce(func.sum(Entry.delta), 0)).where(
            Entry.account_id == sender.id,
            Entry.batch_id == data.batch_id
        )
    )

    if balance < data.quantity:
        raise APIError(
            409,
            "insufficient_balance",
            "Sender does not have enough credits"
        )

    # 8. Generate transaction hash
    transaction_id = str(uuid.uuid4())

    # Lock the global audit chain
    db.execute(
        text("SELECT pg_advisory_xact_lock(20261213)")
    )

    previous = db.scalar(
        select(Transaction)
        .order_by(
            Transaction.created_at.desc(),
            Transaction.id.desc()
        )
        .limit(1)
    )

    prev_hash = previous.hash if previous else "0" * 64

    transaction_data = {
        "id": transaction_id,
        "type": "transfer",
        "batch_id": data.batch_id,
        "from_account_id": sender.id,
        "to_account_id": receiver.id,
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

    # 9. Create transaction and double-entry ledger entries
    transaction = Transaction(
        id=transaction_id,
        type="transfer",
        batch_id=data.batch_id,
        from_account_id=sender.id,
        to_account_id=receiver.id,
        quantity=data.quantity,
        beneficiary=None,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        prev_hash=prev_hash,
        hash=transaction_hash
    )

    try:
        db.add(transaction)
        db.flush()

        db.add_all([
            Entry(
                transaction_id=transaction_id,
                account_id=sender.id,
                batch_id=data.batch_id,
                delta=-data.quantity
            ),
            Entry(
                transaction_id=transaction_id,
                account_id=receiver.id,
                batch_id=data.batch_id,
                delta=data.quantity
            )
        ])

        db.commit()
        db.refresh(transaction)

        return transaction

    except IntegrityError:
        db.rollback()

        # Check whether another request used this key concurrently
        existing = db.scalar(
            select(Transaction).where(
                Transaction.idempotency_key == idempotency_key
            )
        )

        if existing:
            if existing.request_hash == request_hash:
                return existing

            raise APIError(
                409,
                "idempotency_key_reused",
                "This Idempotency-Key was already used with a different request"
            )

        raise


import hashlib
import json
import uuid

from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import APIError
from app.model import Account, Batch, Entry, Transaction
from app.schemas import RetirementCreate


def create_retirement(
    db: Session,
    data: RetirementCreate,
    idempotency_key: str | None
):
    # 1. Validate Idempotency-Key
    if not idempotency_key:
        raise APIError(
            400,
            "missing_idempotency_key",
            "Idempotency-Key header is required"
        )

    # 2. Validate beneficiary
    beneficiary = (data.beneficiary or "").strip()

    if not beneficiary:
        raise APIError(
            422,
            "missing_beneficiary",
            "Beneficiary is required for retirement"
        )

    # 3. Generate request hash
    request_data = {
        "type": "retire",
        "batch_id": data.batch_id,
        "account_id": data.account_id,
        "quantity": data.quantity,
        "beneficiary": beneficiary
    }

    request_hash = hashlib.sha256(
        json.dumps(
            request_data,
            sort_keys=True,
            separators=(",", ":")
        ).encode()
    ).hexdigest()

    # 4. Check idempotency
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

    # 5. Reject requests naming internal system accounts
    if data.account_id.upper().startswith("SYS-"):
        raise APIError(
            404,
            "account_not_found",
            "Account not found"
        )

    # 6. Check batch
    batch = db.get(Batch, data.batch_id)

    if not batch:
        raise APIError(
            404,
            "batch_not_found",
            "Batch not found"
        )

    # 7. Lock buyer account to prevent concurrent overspending
    account = db.scalar(
        select(Account)
        .where(Account.id == data.account_id)
        .with_for_update()
    )

    if not account:
        raise APIError(
            404,
            "account_not_found",
            "Account not found"
        )

    if account.type != "buyer":
        raise APIError(
            422,
            "wrong_account_type",
            "Only buyer accounts can retire credits"
        )

    # 8. Find the internal retirement account
    retired_account = db.get(Account, "SYS-RETIRED")

    if not retired_account:
        raise APIError(
            404,
            "account_not_found",
            "System retirement account not found"
        )

    # 9. Check available balance
    balance = db.scalar(
        select(func.coalesce(func.sum(Entry.delta), 0)).where(
            Entry.account_id == account.id,
            Entry.batch_id == data.batch_id
        )
    )

    if balance < data.quantity:
        raise APIError(
            409,
            "insufficient_balance",
            "Account does not have enough credits"
        )

    # 10. Generate transaction hash
    transaction_id = str(uuid.uuid4())

    previous = db.scalar(
        select(Transaction)
        .order_by(
            Transaction.created_at.desc(),
            Transaction.id.desc()
        )
        .limit(1)
    )

    # Lock the global audit chain
    db.execute(
        text("SELECT pg_advisory_xact_lock(20261213)")
    )

    prev_hash = previous.hash if previous else "0" * 64

    transaction_data = {
        "id": transaction_id,
        "type": "retire",
        "batch_id": data.batch_id,
        "from_account_id": account.id,
        "to_account_id": retired_account.id,
        "quantity": data.quantity,
        "beneficiary": beneficiary
    }

    canonical_json = json.dumps(
        transaction_data,
        sort_keys=True,
        separators=(",", ":")
    )

    transaction_hash = hashlib.sha256(
        (prev_hash + canonical_json).encode()
    ).hexdigest()

    # 11. Create transaction and ledger entries
    transaction = Transaction(
        id=transaction_id,
        type="retire",
        batch_id=data.batch_id,
        from_account_id=account.id,
        to_account_id=retired_account.id,
        quantity=data.quantity,
        beneficiary=beneficiary,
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
                account_id=account.id,
                batch_id=data.batch_id,
                delta=-data.quantity
            ),
            Entry(
                transaction_id=transaction_id,
                account_id=retired_account.id,
                batch_id=data.batch_id,
                delta=data.quantity
            )
        ])

        db.commit()
        db.refresh(transaction)

        return transaction

    except IntegrityError:
        db.rollback()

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

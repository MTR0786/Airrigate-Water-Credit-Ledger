
import hashlib
import json

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.model import Account, Batch, Entry, Transaction


def create_canonical_json(transaction):
    transaction_data = {
        "id": transaction.id,
        "type": transaction.type,
        "batch_id": transaction.batch_id,
        "from_account_id": transaction.from_account_id,
        "to_account_id": transaction.to_account_id,
        "quantity": transaction.quantity,
        "beneficiary": transaction.beneficiary
    }

    return json.dumps(
        transaction_data,
        sort_keys=True,
        separators=(",", ":")
    )


def verify_audit(db: Session):
    # 1. Fetch transactions in chronological order
    transactions = db.scalars(
        select(Transaction).order_by(
            Transaction.created_at,
            Transaction.id
        )
    ).all()

    entries = db.scalars(select(Entry)).all()
    batches = db.scalars(select(Batch)).all()
    accounts = db.scalars(select(Account)).all()

    # 2. Verify hash chain
    previous_hash = "0" * 64
    chain_valid = True
    first_broken_tx = None

    for transaction in transactions:
        if transaction.prev_hash != previous_hash:
            chain_valid = False
            first_broken_tx = transaction.id
            break

        canonical_json = create_canonical_json(transaction)

        expected_hash = hashlib.sha256(
            (previous_hash + canonical_json).encode()
        ).hexdigest()

        if transaction.hash != expected_hash:
            chain_valid = False
            first_broken_tx = transaction.id
            break

        previous_hash = transaction.hash

    # 3. Verify ledger entries against transactions
    entries_by_transaction = {}

    for entry in entries:
        entries_by_transaction.setdefault(
            entry.transaction_id, []
        ).append(entry)

    balances_match = True

    for transaction in transactions:
        transaction_entries = entries_by_transaction.get(
            transaction.id, []
        )

        expected_entries = {
            transaction.from_account_id: -transaction.quantity,
            transaction.to_account_id: transaction.quantity
        }

        actual_entries = {}

        for entry in transaction_entries:
            actual_entries[entry.account_id] = (
                actual_entries.get(entry.account_id, 0) + entry.delta
            )

        if actual_entries != expected_entries:
            balances_match = False
            break

    # Also ensure there are no entries without a transaction
    transaction_ids = {tx.id for tx in transactions}

    if any(entry.transaction_id not in transaction_ids for entry in entries):
        balances_match = False

    # 4. Check for negative balances in normal accounts
    account_balances = db.execute(
        select(
            Entry.account_id,
            Entry.batch_id,
            func.sum(Entry.delta).label("balance")
        )
        .group_by(Entry.account_id, Entry.batch_id)
    ).all()

    no_negative_balances = True

    for row in account_balances:
        if row.account_id.startswith("SYS-"):
            continue

        if row.balance < 0:
            no_negative_balances = False
            break

    # 5. Verify batch totals
    batches_balanced = True

    for batch in batches:
        total_entries = sum(
            entry.delta
            for entry in entries
            if entry.batch_id == batch.id
        )

        outstanding = sum(
            entry.delta
            for entry in entries
            if entry.batch_id == batch.id
            and not entry.account_id.startswith("SYS-")
        )

        retired = sum(
            entry.delta
            for entry in entries
            if entry.batch_id == batch.id
            and entry.account_id == "SYS-RETIRED"
        )

        if total_entries != 0:
            batches_balanced = False
            break

        if batch.quantity_issued != outstanding + retired:
            batches_balanced = False
            break

    # 6. Final audit response
    ok = (
        chain_valid
        and balances_match
        and no_negative_balances
        and batches_balanced
    )

    return {
        "ok": ok,
        "transactions": len(transactions),
        "chain_valid": chain_valid,
        "first_broken_tx": first_broken_tx,
        "balances_match": balances_match,
        "no_negative_balances": no_negative_balances,
        "batches_balanced": batches_balanced
    }


from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.errors import APIError
from app.model import Account, Entry, Transaction


def get_account_balances(db: Session, account_id: str):
    if account_id.upper().startswith("SYS-"):
        raise APIError(404, "account_not_found", "Account not found")

    account = db.get(Account, account_id)

    if not account:
        raise APIError(404, "account_not_found", "Account not found")

    results = db.execute(
        select(
            Entry.batch_id,
            func.sum(Entry.delta).label("balance")
        )
        .where(Entry.account_id == account_id)
        .group_by(Entry.batch_id)
        .order_by(Entry.batch_id)
    ).all()

    return {
        "account_id": account_id,
        "balances": [
            {
                "batch_id": row.batch_id,
                "balance": row.balance
            }
            for row in results
        ]
    }


def get_account_statement(
    db: Session,
    account_id: str,
    cursor: str | None = None,
    limit: int = 50
):
    if account_id.upper().startswith("SYS-"):
        raise APIError(404, "account_not_found", "Account not found")

    account = db.get(Account, account_id)

    if not account:
        raise APIError(404, "account_not_found", "Account not found")

    results = db.execute(
        select(Entry, Transaction)
        .join(Transaction, Entry.transaction_id == Transaction.id)
        .where(Entry.account_id == account_id)
        .order_by(Transaction.created_at, Transaction.id)
    ).all()

    # Calculate running balances separately for each batch.
    running_balances = {}
    start_index = 0

    if cursor:
        cursor_index = next(
            (
                i for i, (entry, transaction) in enumerate(results)
                if transaction.id == cursor
            ),
            None
        )

        if cursor_index is None:
            raise APIError(
                400,
                "invalid_cursor",
                "Statement cursor is invalid"
            )

        start_index = cursor_index + 1

    # Include earlier entries when calculating running balances.
    for entry, transaction in results[:start_index]:
        running_balances[entry.batch_id] = (
            running_balances.get(entry.batch_id, 0) + entry.delta
        )

    remaining = results[start_index:]
    page = remaining[:limit]
    has_more = len(remaining) > limit

    entries = []

    for entry, transaction in page:
        current_balance = (
            running_balances.get(entry.batch_id, 0) + entry.delta
        )

        running_balances[entry.batch_id] = current_balance

        entries.append({
            "transaction_id": transaction.id,
            "batch_id": entry.batch_id,
            "delta": entry.delta,
            "created_at": transaction.created_at,
            "running_balance": current_balance
        })

    next_cursor = (
        page[-1][1].id if has_more and page else None
    )

    return {
        "account_id": account_id,
        "entries": entries,
        "next_cursor": next_cursor
    }

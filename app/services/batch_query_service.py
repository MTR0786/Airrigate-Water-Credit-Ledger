
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.errors import APIError
from app.model import Batch, Entry, Account


def get_batch_details(db: Session, batch_id: str):
    # 1. Find batch
    batch = db.get(Batch, batch_id)

    if not batch:
        raise APIError(
            404,
            "batch_not_found",
            "Batch not found"
        )

    # 2. Calculate outstanding credits
    outstanding = db.scalar(
        select(func.coalesce(func.sum(Entry.delta), 0))
        .where(
            Entry.batch_id == batch_id,
            Entry.account_id != "SYS-ISSUANCE",
            Entry.account_id != "SYS-RETIRED"
        )
    )

    # 3. Calculate retired credits
    retired = db.scalar(
        select(func.coalesce(func.sum(Entry.delta), 0))
        .where(
            Entry.batch_id == batch_id,
            Entry.account_id == "SYS-RETIRED"
        )
    )

    return {
        "id": batch.id,
        "project_account_id": batch.project_account_id,
        "vintage": batch.vintage,
        "quantity_issued": batch.quantity_issued,
        "outstanding": outstanding,
        "retired": retired
    }

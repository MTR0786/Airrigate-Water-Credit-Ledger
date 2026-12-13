
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import APIError
from app.model import Account
from app.schemas import AccountCreate


def create_account(db: Session, data: AccountCreate):

    if data.id.upper().startswith("SYS-"):
        raise APIError(
            422,
            "invalid_account_id",
            "Account IDs starting with SYS- are reserved"
        )

    existing = db.scalar(
        select(Account).where(Account.id == data.id)
    )

    if existing:
        raise APIError(409, "account_exists", "Account ID already exists")

    account = Account(
        id=data.id,
        name=data.name,
        type=data.type
    )

    db.add(account)

    try:
        db.commit()
        db.refresh(account)
    except IntegrityError:
        db.rollback()
        raise APIError(409, "account_exists", "Account ID already exists")

    return account

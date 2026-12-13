
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import BalanceResponse, StatementResponse
from app.services.balance_service import (
    get_account_balances,
    get_account_statement
)

router = APIRouter(tags=["Balances and Statements"])


@router.get(
    "/accounts/{account_id}/balances",
    response_model=BalanceResponse
)
def account_balances(
    account_id: str,
    db: Session = Depends(get_db)
):
    return get_account_balances(db, account_id)


@router.get(
    "/accounts/{account_id}/statement",
    response_model=StatementResponse
)
def account_statement(
    account_id: str,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return get_account_statement(
        db,
        account_id,
        cursor,
        limit
    )

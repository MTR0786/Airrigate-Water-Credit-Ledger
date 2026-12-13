
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import AccountCreate, AccountResponse
from app.services.account_service import create_account

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.post("", response_model=AccountResponse, status_code=201)
def create_account_route(
    data: AccountCreate,
    db: Session = Depends(get_db)
):
    return create_account(db, data)

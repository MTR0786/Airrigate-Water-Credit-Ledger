
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import TransferCreate, TransactionResponse
from app.services.transfer_service import create_transfer

router = APIRouter(prefix="/transfers", tags=["Transfers"])


@router.post("", response_model=TransactionResponse, status_code=201)
def transfer_credits(
    data: TransferCreate,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key"
    ),
    db: Session = Depends(get_db)
):
    return create_transfer(db, data, idempotency_key)

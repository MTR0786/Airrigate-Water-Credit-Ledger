
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import RetirementCreate, TransactionResponse
from app.services.retirement_service import create_retirement

router = APIRouter(prefix="/retirements", tags=["Retirements"])


@router.post("", response_model=TransactionResponse, status_code=201)
def retire_credits(
    data: RetirementCreate,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key"
    ),
    db: Session = Depends(get_db)
):
    return create_retirement(db, data, idempotency_key)

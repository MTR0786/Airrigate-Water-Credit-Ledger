
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import BatchCreate, BatchResponse
from app.services.batch_service import create_batch

router = APIRouter(prefix="/batches", tags=["Batches"])


@router.post("", response_model=BatchResponse, status_code=201)
def issue_batch(
    data: BatchCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db)
):
    return create_batch(db, data, idempotency_key)

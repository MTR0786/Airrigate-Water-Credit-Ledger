
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.batch_query_service import get_batch_details

router = APIRouter(prefix="/batches", tags=["Batches"])


@router.get("/{batch_id}")
def batch_details(
    batch_id: str,
    db: Session = Depends(get_db)
):
    return get_batch_details(db, batch_id)


from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import AuditResponse
from app.services.audit_service import verify_audit

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("/verify", response_model=AuditResponse)
def audit_verification(
    db: Session = Depends(get_db)
):
    return verify_audit(db)

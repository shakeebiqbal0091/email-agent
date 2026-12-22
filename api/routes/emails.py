"""
Email endpoints — list, retrieve, and filter emails.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from database import get_db
from database.models import Email
from api.schemas import EmailSummary, EmailDetail

router = APIRouter(prefix="/emails", tags=["emails"])


@router.get("/", response_model=list[EmailSummary])
def list_emails(
    status: Optional[str] = Query(None, description="Filter by status"),
    category: Optional[str] = Query(None, description="Filter by category"),
    is_critical: Optional[bool] = Query(None, description="Filter critical only"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
):
    """List emails with optional filters."""
    with get_db() as db:
        query = db.query(Email)
        if status:
            query = query.filter(Email.status == status)
        if category:
            query = query.filter(Email.category == category)
        if is_critical is not None:
            query = query.filter(Email.is_critical == is_critical)

        emails = (
            query.order_by(Email.received_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return emails


@router.get("/pending-approval", response_model=list[EmailSummary])
def list_pending_approvals():
    """Return all emails currently waiting for owner action."""
    with get_db() as db:
        emails = (
            db.query(Email)
            .filter(Email.status == "pending_approval")
            .order_by(Email.received_at.desc())
            .all()
        )
        return emails


@router.get("/{email_id}", response_model=EmailDetail)
def get_email(email_id: int):
    """Get full details for a single email including reply and entities."""
    with get_db() as db:
        email = db.query(Email).filter(Email.id == email_id).first()
        if not email:
            raise HTTPException(status_code=404, detail=f"Email {email_id} not found")
        return email

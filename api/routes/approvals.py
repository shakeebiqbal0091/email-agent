"""
Approval endpoints — Approve, Edit, or Reject critical emails.
Called from the dashboard or WhatsApp deep link.
"""

from fastapi import APIRouter, HTTPException
from api.schemas import ApproveRequest, EditRequest, RejectRequest, ApprovalResponse
from approval.workflow import approve_reply, edit_and_send_reply, reject_reply
from database import get_db
from database.models import Email

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _get_email_or_404(email_id: int):
    with get_db() as db:
        email = db.query(Email).filter(Email.id == email_id).first()
        if not email:
            raise HTTPException(status_code=404, detail=f"Email {email_id} not found")
        return email


@router.post("/{email_id}/approve", response_model=ApprovalResponse)
def approve(email_id: int, body: ApproveRequest):
    """Approve and send the AI-drafted reply."""
    _get_email_or_404(email_id)
    success = approve_reply(email_id, approved_by=body.approved_by)
    return ApprovalResponse(
        success=success,
        email_id=email_id,
        new_status="approved" if success else "failed",
        message="Reply sent successfully" if success else "Failed to send reply",
    )


@router.post("/{email_id}/edit", response_model=ApprovalResponse)
def edit_and_send(email_id: int, body: EditRequest):
    """Send an owner-modified reply."""
    _get_email_or_404(email_id)
    success = edit_and_send_reply(
        email_id=email_id,
        edited_subject=body.subject,
        edited_body=body.body,
        approved_by=body.approved_by,
    )
    return ApprovalResponse(
        success=success,
        email_id=email_id,
        new_status="edited" if success else "failed",
        message="Edited reply sent successfully" if success else "Failed to send reply",
    )


@router.post("/{email_id}/reject", response_model=ApprovalResponse)
def reject(email_id: int, body: RejectRequest):
    """Reject the reply — mark as closed, do NOT send."""
    _get_email_or_404(email_id)
    success = reject_reply(
        email_id=email_id,
        reason=body.reason,
        rejected_by=body.rejected_by,
    )
    return ApprovalResponse(
        success=success,
        email_id=email_id,
        new_status="rejected",
        message="Reply rejected and closed",
    )

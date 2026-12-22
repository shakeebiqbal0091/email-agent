"""
Approval Workflow — Human-in-the-loop state management.

States: PENDING_APPROVAL → APPROVED | EDITED | REJECTED

Business rules enforced here:
- Never auto-send a critical email (score >= threshold)
- Approval timeout = 24 hours → re-notify
- On APPROVED: send AI draft
- On EDITED: send owner's modified version
- On REJECTED: close, log reason, do NOT send
"""

from datetime import datetime, timedelta
from loguru import logger
from database import get_db
from database.models import Email, Reply
from ingestion.gmail_client import send_reply


APPROVAL_TIMEOUT_HOURS = 24


def approve_reply(email_id: int, approved_by: str = "owner") -> bool:
    """
    Approve the AI-generated draft reply and send it.

    Args:
        email_id: DB ID of the email
        approved_by: Identifier of who approved (for audit log)

    Returns:
        True if email was sent successfully, False otherwise.
    """
    with get_db() as db:
        email = db.query(Email).filter(Email.id == email_id).first()
        reply = db.query(Reply).filter(Reply.email_id == email_id).first()

        if not email or not reply:
            logger.error(f"approve_reply: email_id={email_id} not found")
            return False

        if reply.status not in ("pending",):
            logger.warning(f"Reply for email_id={email_id} is already in status={reply.status}")
            return False

        # Send the AI draft
        success = send_reply(
            original_message_id=email.gmail_message_id,
            reply_subject=reply.ai_draft_subject,
            reply_body=reply.ai_draft_body,
        )

        if success:
            reply.final_subject = reply.ai_draft_subject
            reply.final_body = reply.ai_draft_body
            reply.status = "approved"
            reply.sent_at = datetime.utcnow()
            reply.approved_by = approved_by
            email.status = "approved"
            logger.info(f"Reply approved and sent for email_id={email_id}")
        else:
            email.status = "failed"
            logger.error(f"Reply send failed for email_id={email_id} after approval")

        return success


def edit_and_send_reply(
    email_id: int,
    edited_subject: str,
    edited_body: str,
    approved_by: str = "owner",
) -> bool:
    """
    Send an owner-edited version of the reply.

    Args:
        email_id: DB ID of the email
        edited_subject: Owner's modified subject
        edited_body: Owner's modified body
        approved_by: Identifier for audit log

    Returns:
        True if sent successfully, False otherwise.
    """
    with get_db() as db:
        email = db.query(Email).filter(Email.id == email_id).first()
        reply = db.query(Reply).filter(Reply.email_id == email_id).first()

        if not email or not reply:
            logger.error(f"edit_and_send_reply: email_id={email_id} not found")
            return False

        success = send_reply(
            original_message_id=email.gmail_message_id,
            reply_subject=edited_subject,
            reply_body=edited_body,
        )

        if success:
            reply.final_subject = edited_subject
            reply.final_body = edited_body
            reply.status = "edited"
            reply.sent_at = datetime.utcnow()
            reply.approved_by = approved_by
            email.status = "edited"
            logger.info(f"Edited reply sent for email_id={email_id}")
        else:
            email.status = "failed"
            logger.error(f"Edited reply send failed for email_id={email_id}")

        return success


def reject_reply(email_id: int, reason: str = "", rejected_by: str = "owner") -> bool:
    """
    Reject the reply — mark as closed, do NOT send.

    Args:
        email_id: DB ID of the email
        reason: Owner's reason for rejection (for audit)
        rejected_by: Identifier for audit log

    Returns:
        True if state updated successfully.
    """
    with get_db() as db:
        email = db.query(Email).filter(Email.id == email_id).first()
        reply = db.query(Reply).filter(Reply.email_id == email_id).first()

        if not email or not reply:
            logger.error(f"reject_reply: email_id={email_id} not found")
            return False

        reply.status = "rejected"
        reply.approved_by = rejected_by
        email.status = "rejected"
        logger.info(f"Reply rejected for email_id={email_id}, reason='{reason}'")
        return True


def check_and_escalate_timeouts() -> list[int]:
    """
    Find emails pending approval beyond the timeout window and re-notify.

    Should be called periodically by the Celery beat scheduler.

    Returns:
        List of email_ids that were re-escalated.
    """
    from notifications.whatsapp import send_whatsapp_alert
    from notifications.email_notify import send_email_alert

    cutoff = datetime.utcnow() - timedelta(hours=APPROVAL_TIMEOUT_HOURS)
    escalated = []

    with get_db() as db:
        pending_emails = (
            db.query(Email)
            .filter(Email.status == "pending_approval")
            .filter(Email.created_at <= cutoff)
            .all()
        )

        for email in pending_emails:
            reply = db.query(Reply).filter(Reply.email_id == email.id).first()
            logger.warning(
                f"Timeout: email_id={email.id} has been pending > {APPROVAL_TIMEOUT_HOURS}h. Re-notifying."
            )

            # Re-send both notification channels
            send_whatsapp_alert(
                email_id=email.id,
                subject=f"[REMINDER] {email.subject}",
                sender=email.sender,
                criticality_score=email.criticality_score or 5,
            )

            if reply:
                send_email_alert(
                    email_id=email.id,
                    subject=f"[REMINDER] {email.subject}",
                    sender=email.sender,
                    criticality_score=email.criticality_score or 5,
                    ai_draft_body=reply.ai_draft_body or "",
                    reasons=["24-hour approval timeout — action still required"],
                )

            escalated.append(email.id)

    return escalated

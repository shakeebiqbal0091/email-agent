"""
Celery Worker — Background email processing pipeline.

Task flow:
  poll_gmail → process_single_email → (auto_send OR queue_for_approval)
  beat schedule: poll_gmail every 2 min, check_timeouts every hour
"""

import os
from datetime import datetime
from celery import Celery
from celery.schedules import crontab
from loguru import logger

from ingestion.gmail_client import fetch_unread_emails
from ingestion.attachment_parser import enrich_email_with_attachments
from ai.classifier import classify_email
from ai.criticality import score_criticality
from ai.entity_extractor import extract_entities
from ai.reply_generator import generate_reply
from fte.calculator import calculate_fte_savings
from notifications.whatsapp import send_whatsapp_alert
from notifications.email_notify import send_email_alert
from ingestion.gmail_client import send_reply as gmail_send_reply
from database import get_db
from database.models import Email, Reply, FteLog, Notification

# Initialize Celery
app = Celery("email_worker", broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"))

# Celery beat schedule
app.conf.beat_schedule = {
    "poll-gmail-every-2-minutes": {
        "task": "workers.email_worker.poll_gmail",
        "schedule": 120.0,  # every 2 minutes
    },
    "check-approval-timeouts-hourly": {
        "task": "workers.email_worker.check_approval_timeouts",
        "schedule": 3600.0,  # every hour
    },
}
app.conf.timezone = "UTC"


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def poll_gmail(self):
    """
    Fetch unread emails from Gmail and queue each one for processing.
    Runs every 2 minutes via Celery beat.
    """
    try:
        emails = fetch_unread_emails(max_results=20)
        logger.info(f"Polled Gmail: {len(emails)} new emails")

        for email_data in emails:
            process_single_email.delay(email_data)

    except Exception as exc:
        logger.error(f"Gmail poll failed: {exc}")
        raise self.retry(exc=exc)


@app.task(bind=True, max_retries=3, default_retry_delay=30)
def process_single_email(self, email_data: dict):
    """
    Full pipeline for a single email:
    1. Parse attachments
    2. Classify intent
    3. Score criticality
    4. Extract entities
    5. Generate reply draft
    6. Route: auto-send (routine) or queue for approval (critical)
    7. Log FTE savings
    """
    gmail_id = email_data.get("id", "unknown")
    logger.info(f"Processing email: gmail_id={gmail_id}, subject={email_data.get('subject', '')[:60]}")

    # --- Save initial email record ---
    with get_db() as db:
        # Idempotency check — don't reprocess same email
        existing = db.query(Email).filter(
            Email.gmail_message_id == gmail_id
        ).first()
        if existing:
            logger.debug(f"Email {gmail_id} already processed, skipping")
            return

        db_email = Email(
            gmail_message_id=gmail_id,
            sender=email_data.get("sender", ""),
            subject=email_data.get("subject", ""),
            body=email_data.get("body", ""),  # stored, logged only at DEBUG
            received_at=datetime.utcnow(),
            status="received",
        )
        db.add(db_email)
        db.flush()  # get db_email.id without committing
        email_id = db_email.id

    try:
        # Step 1: Enrich with attachment text
        email_data = enrich_email_with_attachments(email_data)

        # Step 2: Classify
        classification = classify_email(email_data)

        # Step 3: Score criticality
        criticality = score_criticality(email_data, classification)

        # Step 4: Extract entities
        entities = extract_entities(email_data)

        # Step 5: Generate reply draft
        reply_draft = generate_reply(email_data, classification)

        # --- Update email record with AI results ---
        with get_db() as db:
            db_email = db.query(Email).filter(Email.id == email_id).first()
            db_email.category = classification["category"]
            db_email.criticality_score = criticality["score"]
            db_email.is_critical = criticality["is_critical"]
            db_email.entities = entities
            db_email.status = "classified"

            db_reply = Reply(
                email_id=email_id,
                ai_draft_subject=reply_draft["subject"],
                ai_draft_body=reply_draft["body"],
                status="pending",
            )
            db.add(db_reply)

        # Step 6: Route based on criticality
        if criticality["is_critical"]:
            _handle_critical_email(email_id, email_data, criticality, reply_draft)
        else:
            _handle_routine_email(email_id, email_data, reply_draft)

        # Step 7: Log FTE savings (one email = one unit)
        _log_fte_savings(1)

    except Exception as exc:
        logger.error(f"Pipeline failed for email_id={email_id}: {exc}")
        # Business rule: never silently drop — mark as failed
        with get_db() as db:
            db_email = db.query(Email).filter(Email.id == email_id).first()
            if db_email:
                db_email.status = "failed"
        raise self.retry(exc=exc)


def _handle_routine_email(email_id: int, email_data: dict, reply_draft: dict):
    """Auto-send reply for routine emails (score 0–4)."""
    success = gmail_send_reply(
        original_message_id=email_data["id"],
        reply_subject=reply_draft["subject"],
        reply_body=reply_draft["body"],
    )

    with get_db() as db:
        db_email = db.query(Email).filter(Email.id == email_id).first()
        db_reply = db.query(Reply).filter(Reply.email_id == email_id).first()

        if success:
            db_reply.final_subject = reply_draft["subject"]
            db_reply.final_body = reply_draft["body"]
            db_reply.status = "auto_sent"
            db_reply.sent_at = datetime.utcnow()
            db_email.status = "auto_replied"
            logger.info(f"Auto-reply sent for email_id={email_id}")
        else:
            db_email.status = "failed"
            logger.error(f"Auto-reply send failed for email_id={email_id}")


def _handle_critical_email(
    email_id: int,
    email_data: dict,
    criticality: dict,
    reply_draft: dict,
):
    """Queue critical email for human approval and notify owner."""
    with get_db() as db:
        db_email = db.query(Email).filter(Email.id == email_id).first()
        db_email.status = "pending_approval"

    # Notify via WhatsApp
    wa_success = send_whatsapp_alert(
        email_id=email_id,
        subject=email_data.get("subject", ""),
        sender=email_data.get("sender", ""),
        criticality_score=criticality["score"],
    )

    # Notify via Email
    email_success = send_email_alert(
        email_id=email_id,
        subject=email_data.get("subject", ""),
        sender=email_data.get("sender", ""),
        criticality_score=criticality["score"],
        ai_draft_body=reply_draft["body"],
        reasons=criticality.get("reasons", []),
    )

    # Log notifications
    with get_db() as db:
        for channel, success in [("whatsapp", wa_success), ("email", email_success)]:
            notif = Notification(
                email_id=email_id,
                channel=channel,
                status="sent" if success else "failed",
            )
            db.add(notif)

    logger.info(
        f"Critical email email_id={email_id} queued for approval. "
        f"WhatsApp={wa_success}, Email={email_success}"
    )


def _log_fte_savings(emails_count: int):
    """Record FTE savings for a batch of processed emails."""
    from fte.calculator import calculate_fte_savings

    savings = calculate_fte_savings(emails_count)
    with get_db() as db:
        log = FteLog(
            date=datetime.utcnow(),
            emails_processed=savings["emails_processed"],
            minutes_saved=savings["minutes_saved"],
            fte_saved=savings["fte_saved"],
            cost_saved_usd=savings["cost_saved_usd"],
        )
        db.add(log)


@app.task
def check_approval_timeouts():
    """Re-notify owner for emails pending approval > 24 hours."""
    from approval.workflow import check_and_escalate_timeouts
    escalated = check_and_escalate_timeouts()
    logger.info(f"Timeout check: {len(escalated)} emails re-escalated")

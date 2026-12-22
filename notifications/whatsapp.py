"""
WhatsApp Notifications via Twilio.

Sends critical email alerts to the owner's WhatsApp number.
Includes a deep link to the approval dashboard.
"""

import os
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from loguru import logger


def send_whatsapp_alert(email_id: int, subject: str, sender: str, criticality_score: int) -> bool:
    """
    Send a WhatsApp notification to the owner about a critical email.

    Args:
        email_id: DB ID of the email (used for approval deep link)
        subject: Email subject line
        sender: Sender's email address
        criticality_score: Score 5–10

    Returns:
        True if sent successfully, False otherwise.
    """
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_WHATSAPP_FROM")
    to_number = os.getenv("OWNER_WHATSAPP_NUMBER")

    if not all([account_sid, auth_token, from_number, to_number]):
        logger.warning("Twilio credentials not fully configured — skipping WhatsApp notification")
        return False

    # Build the message with approval link
    dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8501")
    message_body = (
        f"🚨 *Critical Email Alert*\n\n"
        f"*From:* {sender}\n"
        f"*Subject:* {subject}\n"
        f"*Criticality Score:* {criticality_score}/10\n\n"
        f"Action required — Approve, Edit, or Reject:\n"
        f"{dashboard_url}?email_id={email_id}"
    )

    try:
        client = Client(account_sid, auth_token)
        message = client.messages.create(
            body=message_body,
            from_=from_number,
            to=to_number,
        )
        logger.info(f"WhatsApp alert sent for email_id={email_id}, SID={message.sid}")
        return True

    except TwilioRestException as e:
        logger.error(f"Twilio WhatsApp send failed for email_id={email_id}: {e}")
        return False

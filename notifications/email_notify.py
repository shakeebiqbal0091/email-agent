"""
Email Notifications via SendGrid.

Sends structured alert emails to the owner when a critical email arrives.
"""

import os
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from loguru import logger


def send_email_alert(
    email_id: int,
    subject: str,
    sender: str,
    criticality_score: int,
    ai_draft_body: str,
    reasons: list[str],
) -> bool:
    """
    Send an email alert to the owner about a critical email awaiting approval.

    Args:
        email_id: DB ID for the approval deep link
        subject: Original email subject
        sender: Original sender address
        criticality_score: Score 5–10
        ai_draft_body: The AI-generated draft reply (for preview)
        reasons: Criticality reasons from scoring engine

    Returns:
        True if sent successfully, False otherwise.
    """
    api_key = os.getenv("SENDGRID_API_KEY")
    owner_email = os.getenv("OWNER_EMAIL")

    if not all([api_key, owner_email]):
        logger.warning("SendGrid not configured — skipping email notification")
        return False

    dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8501")
    reasons_html = "".join(f"<li>{r}</li>" for r in reasons)

    html_content = f"""
    <h2>🚨 Critical Email Requires Your Approval</h2>

    <table style="border-collapse: collapse; width: 100%;">
      <tr><td><b>From:</b></td><td>{sender}</td></tr>
      <tr><td><b>Subject:</b></td><td>{subject}</td></tr>
      <tr><td><b>Criticality Score:</b></td><td>{criticality_score}/10</td></tr>
    </table>

    <h3>Why it was flagged:</h3>
    <ul>{reasons_html}</ul>

    <h3>AI Draft Reply:</h3>
    <blockquote style="background:#f5f5f5; padding:10px; border-left:4px solid #ccc;">
      {ai_draft_body.replace(chr(10), '<br>')}
    </blockquote>

    <p>
      <a href="{dashboard_url}?email_id={email_id}" 
         style="background:#007bff; color:white; padding:10px 20px; 
                text-decoration:none; border-radius:4px;">
        Review &amp; Approve
      </a>
    </p>

    <p style="color:#888; font-size:12px;">
      Note: If no action is taken within 24 hours, you will receive a follow-up alert.
    </p>
    """

    message = Mail(
        from_email=owner_email,
        to_emails=owner_email,
        subject=f"[ACTION REQUIRED] Critical Email — Score {criticality_score}/10: {subject[:80]}",
        html_content=html_content,
    )

    try:
        sg = SendGridAPIClient(api_key)
        response = sg.send(message)
        logger.info(
            f"Email alert sent for email_id={email_id}, "
            f"status_code={response.status_code}"
        )
        return True

    except Exception as e:
        logger.error(f"SendGrid email alert failed for email_id={email_id}: {e}")
        return False

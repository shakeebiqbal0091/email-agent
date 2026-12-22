"""
Reply Generator — Draft a formal, professional auto-reply to an email.

Input:  email dict + classification result
Output: {"subject": str, "body": str}

Tone is always formal. Reply is self-contained — no internal system details leak.
"""

from loguru import logger
from ai.claude_client import call_claude_json

SYSTEM_PROMPT = """You are a professional business email reply writer for a corporate email processing system.

Your task: Write a formal, professional reply to the incoming email.

Strict rules:
1. Tone must ALWAYS be formal and professional — never casual, regardless of the sender's tone
2. Reply must be self-contained — do not mention any internal systems, AI, or automation
3. Acknowledge the email's main point in the first sentence
4. If it's a routine inquiry, provide a helpful response
5. If it's a complaint, acknowledge the concern and indicate it will be reviewed
6. If it's an invoice/payment issue, acknowledge receipt and mention it will be processed
7. If it's a request, acknowledge and give an estimated response time (e.g. "within 2 business days")
8. Close with a professional sign-off
9. Keep replies concise — 3–5 short paragraphs maximum

Respond ONLY with a valid JSON object. No explanation, no markdown, no preamble.
Format: {"subject": "Re: <original subject>", "body": "<full reply text>"}"""


def generate_reply(email: dict, classification: dict) -> dict:
    """
    Generate a formal auto-reply for a given email.

    Args:
        email: Dict with subject, body, sender, attachments[]
        classification: Output from classifier.py — {"category": str, "confidence": float}

    Returns:
        {"subject": str, "body": str}
        Falls back to a safe generic reply on failure.
    """
    category = classification.get("category", "general")

    prompt = f"""Write a professional reply to this {category} email:

From: {email.get('sender', '')}
Subject: {email.get('subject', '')}
Body:
{email.get('body', '')[:2000]}

Category: {category}
Generate the reply now."""

    try:
        result = call_claude_json(SYSTEM_PROMPT, prompt, max_tokens=1500)

        subject = result.get("subject", f"Re: {email.get('subject', '')}")
        body = result.get("body", "")

        if not body:
            raise ValueError("Empty reply body returned by Claude")

        logger.info(f"Reply generated for email: {email.get('subject', '')[:50]}")
        return {"subject": subject, "body": body}

    except Exception as e:
        logger.error(f"Reply generation failed: {e}. Using fallback reply.")
        # Safe fallback — a generic professional acknowledgment
        return {
            "subject": f"Re: {email.get('subject', 'Your Email')}",
            "body": (
                "Dear Sender,\n\n"
                "Thank you for reaching out. We have received your email and will review it "
                "shortly. A member of our team will respond within 2 business days.\n\n"
                "We appreciate your patience.\n\n"
                "Best regards,\n"
                "The Team"
            ),
        }

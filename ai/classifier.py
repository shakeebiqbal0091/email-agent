"""
Email Classifier — Classify incoming emails into predefined business categories.

Input:  email dict {subject, body, sender, attachments[]}
Output: {"category": str, "confidence": float}
"""

from loguru import logger
from ai.claude_client import call_claude_json

# Valid categories — expand here if business needs grow
VALID_CATEGORIES = {"invoice", "complaint", "inquiry", "request", "hr", "legal", "general"}

SYSTEM_PROMPT = """You are a professional email classification assistant for a business email processing system.
Your job is to classify incoming business emails into exactly one category.

Categories and their definitions:
- invoice: Emails about payments, invoices, billing, purchase orders, or financial transactions
- complaint: Emails expressing dissatisfaction, issues, problems, or negative feedback
- inquiry: Questions, information requests, or general queries
- request: Action requests, service requests, or tasks being assigned
- hr: HR-related matters — hiring, leave, payroll, policies, employee issues
- legal: Legal notices, contracts, compliance issues, regulatory matters
- general: Anything that doesn't fit the above categories

Respond ONLY with a valid JSON object. No explanation, no markdown, no preamble.
Format: {"category": "<category>", "confidence": <0.0 to 1.0>}"""


def classify_email(email: dict) -> dict:
    """
    Classify an email into a business category.

    Args:
        email: Dict with keys: subject, body, sender, attachments[]

    Returns:
        {"category": str, "confidence": float}
        Falls back to {"category": "general", "confidence": 0.0} on any failure.
    """
    prompt = f"""Classify this email:

From: {email.get('sender', '')}
Subject: {email.get('subject', '')}
Body:
{email.get('body', '')[:2000]}"""  # cap at 2000 chars to manage tokens

    try:
        result = call_claude_json(SYSTEM_PROMPT, prompt, max_tokens=100)

        # Validate the response structure
        category = result.get("category", "general").lower()
        confidence = float(result.get("confidence", 0.5))

        if category not in VALID_CATEGORIES:
            logger.warning(f"Claude returned unknown category '{category}', defaulting to 'general'")
            category = "general"

        confidence = max(0.0, min(1.0, confidence))  # clamp to [0, 1]

        logger.info(f"Email classified: category={category}, confidence={confidence:.2f}")
        return {"category": category, "confidence": confidence}

    except Exception as e:
        logger.error(f"Classification failed for email '{email.get('subject', '')}': {e}")
        # Business rule: never drop an email — return safe default
        return {"category": "general", "confidence": 0.0}

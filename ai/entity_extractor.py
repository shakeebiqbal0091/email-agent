"""
Entity Extractor — Pull structured data points from email content.

Useful for downstream routing, FTE reporting, and audit trails.
Input:  email dict
Output: dict of extracted entities
"""

from loguru import logger
from ai.claude_client import call_claude_json

SYSTEM_PROMPT = """You are an entity extraction engine for a business email processing system.
Extract key structured data from the email.

Respond ONLY with a valid JSON object. No explanation, no markdown, no preamble.
Format:
{
  "names": ["list of person names mentioned"],
  "organizations": ["list of company/org names"],
  "dates": ["list of dates or deadlines mentioned"],
  "amounts": ["list of monetary amounts e.g. $5,000"],
  "references": ["invoice numbers, ticket IDs, contract references, case numbers"],
  "action_required": "brief 1-sentence summary of what action is needed (or null)"
}

Use empty lists [] if nothing found. Never omit a key."""


def extract_entities(email: dict) -> dict:
    """
    Extract named entities and structured data from email.

    Args:
        email: Dict with subject, body, sender, attachments[]

    Returns:
        Dict with keys: names, organizations, dates, amounts, references, action_required
        Falls back to empty structure on failure.
    """
    prompt = f"""Extract entities from this email:

From: {email.get('sender', '')}
Subject: {email.get('subject', '')}
Body:
{email.get('body', '')[:2000]}"""

    try:
        result = call_claude_json(SYSTEM_PROMPT, prompt, max_tokens=400)

        # Ensure all expected keys exist with safe defaults
        extracted = {
            "names": result.get("names", []),
            "organizations": result.get("organizations", []),
            "dates": result.get("dates", []),
            "amounts": result.get("amounts", []),
            "references": result.get("references", []),
            "action_required": result.get("action_required"),
        }

        logger.debug(f"Entities extracted: {extracted}")
        return extracted

    except Exception as e:
        logger.error(f"Entity extraction failed: {e}")
        return {
            "names": [],
            "organizations": [],
            "dates": [],
            "amounts": [],
            "references": [],
            "action_required": None,
        }

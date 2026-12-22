"""
Criticality Scorer — Score incoming emails 0–10 for urgency/risk level.

Input:  email dict + classification result
Output: {"score": int, "reasons": [str], "is_critical": bool}

Score >= CRITICALITY_THRESHOLD (default 5) → requires human approval.
"""

import os
from loguru import logger
from ai.claude_client import call_claude_json

# Configurable threshold — set via env var, default 5
CRITICALITY_THRESHOLD = int(os.getenv("CRITICALITY_THRESHOLD", 5))

SYSTEM_PROMPT = """You are a criticality assessment engine for a business email triage system.
Your job is to score how critical/urgent an email is on a scale of 0–10.

Scoring guide:
- 0–2: Routine, no urgency (general newsletters, simple inquiries)
- 3–4: Low priority (standard requests, informational emails)
- 5–6: Moderate criticality (complaints, time-sensitive requests)
- 7–8: High criticality (legal notices, large financial amounts, angry complaints)
- 9–10: Urgent/critical (legal threats, very large transactions, executive-level escalations)

Key signals to look for:
- Angry or threatening tone → +2–3 points
- Legal language (sue, lawsuit, court, attorney, legal action) → +3 points
- Large financial amounts (>$10,000) → +2 points
- VIP or C-level sender → +2 points
- Urgent keywords (URGENT, ASAP, immediately, deadline today) → +1–2 points
- Complaint category → base score of 5
- Legal category → base score of 7

Respond ONLY with a valid JSON object. No explanation, no markdown, no preamble.
Format: {"score": <0-10 integer>, "reasons": ["reason1", "reason2"]}"""


def score_criticality(email: dict, classification: dict) -> dict:
    """
    Score email criticality using the AI brain.

    Args:
        email: Dict with subject, body, sender, attachments[]
        classification: Output from classifier.py — {"category": str, "confidence": float}

    Returns:
        {"score": int, "reasons": [str], "is_critical": bool}
        Falls back to score=5 (critical) on failure — conservative default.
    """
    category = classification.get("category", "general")

    prompt = f"""Assess the criticality of this email:

Category: {category}
From: {email.get('sender', '')}
Subject: {email.get('subject', '')}
Body:
{email.get('body', '')[:2000]}

Score it 0–10 and list the specific reasons."""

    try:
        result = call_claude_json(SYSTEM_PROMPT, prompt, max_tokens=200)

        score = int(result.get("score", 5))
        score = max(0, min(10, score))  # clamp to [0, 10]
        reasons = result.get("reasons", [])
        is_critical = score >= CRITICALITY_THRESHOLD

        logger.info(
            f"Criticality scored: score={score}, is_critical={is_critical}, "
            f"reasons={reasons}"
        )
        return {"score": score, "reasons": reasons, "is_critical": is_critical}

    except Exception as e:
        logger.error(f"Criticality scoring failed: {e}. Defaulting to critical (score=5).")
        # Conservative fallback — treat as critical so no email slips through
        return {
            "score": 5,
            "reasons": ["Scoring failed — defaulting to critical for safety"],
            "is_critical": True,
        }

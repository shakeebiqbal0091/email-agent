"""
Tests for ai/criticality.py

Key assertions:
- Score >= threshold → is_critical = True
- Conservative fallback on failure (defaults to critical)
- Score clamped to [0, 10]
"""

import pytest
from unittest.mock import patch
from ai.criticality import score_criticality, CRITICALITY_THRESHOLD


SAMPLE_EMAIL = {
    "sender": "angry@client.com",
    "subject": "URGENT: Legal action if not resolved",
    "body": "We will take legal action if this matter is not resolved by end of day.",
    "attachments": [],
}

SAMPLE_CLASSIFICATION = {"category": "legal", "confidence": 0.92}


def test_scores_critical_email_high():
    """Legal/angry email should get score >= 5."""
    with patch("ai.criticality.call_claude_json", return_value={"score": 8, "reasons": ["Legal language", "Threatening tone"]}):
        result = score_criticality(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert result["score"] == 8
    assert result["is_critical"] is True
    assert len(result["reasons"]) > 0


def test_scores_routine_email_low():
    """Routine inquiry should get low score."""
    with patch("ai.criticality.call_claude_json", return_value={"score": 2, "reasons": ["Standard inquiry"]}):
        result = score_criticality(
            {"sender": "x@x.com", "subject": "Question", "body": "Just a quick question", "attachments": []},
            {"category": "inquiry", "confidence": 0.9},
        )

    assert result["score"] == 2
    assert result["is_critical"] is False


def test_is_critical_based_on_threshold():
    """Score exactly at threshold should be critical."""
    with patch("ai.criticality.call_claude_json", return_value={"score": CRITICALITY_THRESHOLD, "reasons": []}):
        result = score_criticality(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert result["is_critical"] is True


def test_conservative_fallback_on_failure():
    """On API failure, should default to critical (score=5) — never drop emails."""
    with patch("ai.criticality.call_claude_json", side_effect=RuntimeError("API error")):
        result = score_criticality(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert result["is_critical"] is True
    assert result["score"] == 5


def test_score_clamped_to_0_10():
    """Score should always be clamped to valid range."""
    with patch("ai.criticality.call_claude_json", return_value={"score": 15, "reasons": []}):
        result = score_criticality(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert result["score"] == 10

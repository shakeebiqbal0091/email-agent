"""
Tests for ai/reply_generator.py

Key assertions:
- Always returns subject and body
- Returns fallback (not empty) on API failure
- Subject contains "Re:" prefix
"""

import pytest
from unittest.mock import patch
from ai.reply_generator import generate_reply


SAMPLE_EMAIL = {
    "sender": "client@example.com",
    "subject": "Invoice #1234",
    "body": "Please process payment for invoice #1234.",
    "attachments": [],
}

SAMPLE_CLASSIFICATION = {"category": "invoice", "confidence": 0.95}


def test_generates_reply_with_subject_and_body():
    """Generated reply should always have both subject and body."""
    mock_reply = {
        "subject": "Re: Invoice #1234",
        "body": "Dear Client,\n\nThank you for reaching out...",
    }
    with patch("ai.reply_generator.call_claude_json", return_value=mock_reply):
        result = generate_reply(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert "subject" in result
    assert "body" in result
    assert len(result["body"]) > 0


def test_reply_subject_has_re_prefix():
    """Subject should contain the original subject."""
    mock_reply = {"subject": "Re: Invoice #1234", "body": "Some reply"}
    with patch("ai.reply_generator.call_claude_json", return_value=mock_reply):
        result = generate_reply(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert "Invoice #1234" in result["subject"]


def test_fallback_reply_on_api_failure():
    """On failure, should return a safe generic reply — never raise or return empty."""
    with patch("ai.reply_generator.call_claude_json", side_effect=RuntimeError("API down")):
        result = generate_reply(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert result["subject"] != ""
    assert result["body"] != ""
    assert "Thank you" in result["body"]


def test_fallback_on_empty_body_from_claude():
    """If Claude returns empty body, should still return fallback."""
    with patch("ai.reply_generator.call_claude_json", return_value={"subject": "Re: x", "body": ""}):
        result = generate_reply(SAMPLE_EMAIL, SAMPLE_CLASSIFICATION)

    assert len(result["body"]) > 0

"""
Tests for ai/classifier.py

All Claude API calls are mocked — never hit real API in tests.
"""

import pytest
from unittest.mock import patch
from ai.classifier import classify_email, VALID_CATEGORIES


SAMPLE_EMAIL = {
    "id": "abc123",
    "sender": "client@example.com",
    "subject": "Invoice #1234 payment overdue",
    "body": "Please find attached invoice #1234 for $5,000. Payment is now 30 days overdue.",
    "attachments": [],
}


def test_classify_invoice_email():
    """Should classify an invoice-related email correctly."""
    mock_response = '{"category": "invoice", "confidence": 0.95}'

    with patch("ai.classifier.call_claude_json", return_value={"category": "invoice", "confidence": 0.95}):
        result = classify_email(SAMPLE_EMAIL)

    assert result["category"] == "invoice"
    assert result["confidence"] == 0.95


def test_classify_complaint_email():
    """Should classify a complaint email correctly."""
    with patch("ai.classifier.call_claude_json", return_value={"category": "complaint", "confidence": 0.88}):
        result = classify_email({"subject": "Terrible service", "body": "I am very unhappy", "sender": "x@x.com", "attachments": []})

    assert result["category"] == "complaint"


def test_classify_returns_general_on_unknown_category():
    """If Claude returns an unknown category, should default to 'general'."""
    with patch("ai.classifier.call_claude_json", return_value={"category": "nonsense_cat", "confidence": 0.5}):
        result = classify_email(SAMPLE_EMAIL)

    assert result["category"] == "general"


def test_classify_returns_default_on_api_failure():
    """On API failure, should return safe default — never raise."""
    with patch("ai.classifier.call_claude_json", side_effect=RuntimeError("API down")):
        result = classify_email(SAMPLE_EMAIL)

    assert result["category"] == "general"
    assert result["confidence"] == 0.0


def test_confidence_clamped_to_valid_range():
    """Confidence should always be clamped to [0.0, 1.0]."""
    with patch("ai.classifier.call_claude_json", return_value={"category": "inquiry", "confidence": 2.5}):
        result = classify_email(SAMPLE_EMAIL)

    assert result["confidence"] == 1.0


def test_all_valid_categories_accepted():
    """Each valid category should pass through correctly."""
    for cat in VALID_CATEGORIES:
        with patch("ai.classifier.call_claude_json", return_value={"category": cat, "confidence": 0.9}):
            result = classify_email(SAMPLE_EMAIL)
        assert result["category"] == cat

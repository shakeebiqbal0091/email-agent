"""
Tests for fte/calculator.py

FTE formula:
  FTE = (emails × avg_handle_min) / (work_hours × 60)
  Cost = minutes_saved × (hourly_rate / 60)
"""

import pytest
from fte.calculator import calculate_fte_savings, calculate_cumulative_fte


def test_zero_emails_returns_zero_savings():
    result = calculate_fte_savings(0)
    assert result["emails_processed"] == 0
    assert result["minutes_saved"] == 0.0
    assert result["fte_saved"] == 0.0
    assert result["cost_saved_usd"] == 0.0


def test_single_email_savings():
    """With defaults (4 min/email, 8h/FTE, $25/hr), 1 email = 4 min = $1.67."""
    result = calculate_fte_savings(1)
    assert result["emails_processed"] == 1
    assert result["minutes_saved"] == 4.0
    # FTE = 4 / (8 * 60) = 0.00833...
    assert abs(result["fte_saved"] - 0.0083) < 0.001
    # Cost = 4 * (25 / 60) = 1.6666...
    assert abs(result["cost_saved_usd"] - 1.67) < 0.01


def test_100_emails_savings():
    """100 emails × 4 min = 400 min = 0.833 FTE = $166.67 saved."""
    result = calculate_fte_savings(100)
    assert result["emails_processed"] == 100
    assert result["minutes_saved"] == 400.0
    assert abs(result["fte_saved"] - 0.8333) < 0.001
    assert abs(result["cost_saved_usd"] - 166.67) < 0.01


def test_negative_emails_raises():
    """Negative email count should raise ValueError."""
    with pytest.raises(ValueError):
        calculate_fte_savings(-1)


def test_cumulative_calculation():
    """Cumulative should sum all log entries correctly."""
    logs = [
        {"emails_processed": 10, "minutes_saved": 40.0, "fte_saved": 0.083, "cost_saved_usd": 16.67},
        {"emails_processed": 20, "minutes_saved": 80.0, "fte_saved": 0.167, "cost_saved_usd": 33.33},
    ]
    result = calculate_cumulative_fte(logs)
    assert result["total_emails_processed"] == 30
    assert result["total_minutes_saved"] == 120.0
    assert abs(result["total_cost_saved_usd"] - 50.0) < 0.01


def test_cumulative_empty_logs():
    """Empty log list should return zeros."""
    result = calculate_cumulative_fte([])
    assert result["total_emails_processed"] == 0
    assert result["total_fte_saved"] == 0.0

"""
FTE Savings Calculator — Core business value metric.

Formula:
  FTE Saved = (emails_processed × avg_handle_time_min) / (work_hours_per_fte × 60)
  Cost Saved = minutes_saved × (hourly_rate / 60)

Every email processed must update the FTE log (business rule #3).
"""

import os
from loguru import logger


# Load config from env (with sensible defaults)
AVG_HANDLE_TIME_MINUTES = float(os.getenv("AVG_HANDLE_TIME_MINUTES", 4))
WORK_HOURS_PER_FTE = float(os.getenv("WORK_HOURS_PER_FTE", 8))
HOURLY_RATE_USD = float(os.getenv("HOURLY_RATE_USD", 25))


def calculate_fte_savings(emails_processed: int) -> dict:
    """
    Calculate FTE savings for a batch of processed emails.

    Args:
        emails_processed: Number of emails handled by the system in this batch.

    Returns:
        {
            "emails_processed": int,
            "minutes_saved": float,
            "fte_saved": float,       # equivalent human workforce units
            "cost_saved_usd": float   # dollar value of time saved
        }
    """
    if emails_processed < 0:
        raise ValueError(f"emails_processed must be >= 0, got {emails_processed}")

    minutes_saved = emails_processed * AVG_HANDLE_TIME_MINUTES
    fte_saved = minutes_saved / (WORK_HOURS_PER_FTE * 60)
    cost_saved_usd = minutes_saved * (HOURLY_RATE_USD / 60)

    result = {
        "emails_processed": emails_processed,
        "minutes_saved": round(minutes_saved, 2),
        "fte_saved": round(fte_saved, 4),
        "cost_saved_usd": round(cost_saved_usd, 2),
    }

    logger.info(
        f"FTE calculation: {emails_processed} emails → "
        f"{minutes_saved:.1f} min saved → "
        f"{fte_saved:.4f} FTE → "
        f"${cost_saved_usd:.2f} saved"
    )
    return result


def calculate_cumulative_fte(fte_logs: list[dict]) -> dict:
    """
    Aggregate FTE savings across multiple log entries (for dashboard totals).

    Args:
        fte_logs: List of fte_logs records from DB (each has emails_processed, minutes_saved, etc.)

    Returns:
        Aggregated totals dict.
    """
    total_emails = sum(r.get("emails_processed", 0) for r in fte_logs)
    total_minutes = sum(r.get("minutes_saved", 0.0) for r in fte_logs)
    total_fte = sum(r.get("fte_saved", 0.0) for r in fte_logs)
    total_cost = sum(r.get("cost_saved_usd", 0.0) for r in fte_logs)

    return {
        "total_emails_processed": total_emails,
        "total_minutes_saved": round(total_minutes, 2),
        "total_fte_saved": round(total_fte, 4),
        "total_cost_saved_usd": round(total_cost, 2),
    }

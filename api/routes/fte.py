"""
FTE metrics endpoints — live savings data for the dashboard.
"""

from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Query
from database import get_db
from database.models import FteLog
from api.schemas import FteSnapshot, FteSummary
from fte.calculator import calculate_cumulative_fte

router = APIRouter(prefix="/fte", tags=["fte"])


@router.get("/summary", response_model=FteSummary)
def get_fte_summary(
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
):
    """Get cumulative FTE savings, optionally filtered by date range."""
    with get_db() as db:
        query = db.query(FteLog)
        if start_date:
            query = query.filter(FteLog.date >= start_date)
        if end_date:
            query = query.filter(FteLog.date <= end_date)

        logs = query.all()
        log_dicts = [
            {
                "emails_processed": l.emails_processed,
                "minutes_saved": l.minutes_saved,
                "fte_saved": l.fte_saved,
                "cost_saved_usd": l.cost_saved_usd,
            }
            for l in logs
        ]
        totals = calculate_cumulative_fte(log_dicts)
        return FteSummary(
            **totals,
            period_start=start_date,
            period_end=end_date,
        )


@router.get("/logs", response_model=list[FteSnapshot])
def get_fte_logs(limit: int = Query(30, le=365)):
    """Return recent FTE log entries (for sparkline/trend chart)."""
    with get_db() as db:
        logs = (
            db.query(FteLog)
            .order_by(FteLog.date.desc())
            .limit(limit)
            .all()
        )
        return logs

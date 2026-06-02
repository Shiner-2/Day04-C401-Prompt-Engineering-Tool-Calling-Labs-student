from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo


def _today(timezone: str, current_date: str = "") -> date:
    if current_date:
        return date.fromisoformat(current_date)
    return datetime.now(ZoneInfo(timezone)).date()


def date_range(period: str = "today", timezone: str = "Asia/Ho_Chi_Minh", current_date: str = "") -> dict[str, Any]:
    try:
        today = _today(timezone, current_date)
        if period == "today":
            start = end = today
        elif period == "yesterday":
            start = end = today - timedelta(days=1)
        elif period == "last_7_days":
            start, end = today - timedelta(days=6), today
        elif period == "last_30_days":
            start, end = today - timedelta(days=29), today
        elif period == "this_week":
            start = today - timedelta(days=today.weekday())
            end = today
        elif period == "last_week":
            this_week_start = today - timedelta(days=today.weekday())
            start = this_week_start - timedelta(days=7)
            end = this_week_start - timedelta(days=1)
        elif period == "this_month":
            start = today.replace(day=1)
            end = today
        elif period == "last_month":
            first_this_month = today.replace(day=1)
            end = first_this_month - timedelta(days=1)
            start = end.replace(day=1)
        else:
            raise ValueError(f"Unsupported period: {period}")
        return {
            "tool": "date_range",
            "period": period,
            "timezone": timezone,
            "current_date": today.isoformat(),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "days": (end - start).days + 1,
        }
    except Exception as exc:
        return {"tool": "date_range", "error": type(exc).__name__, "message": str(exc)}

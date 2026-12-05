"""Pure-Python RFC 5545 (.ics) calendar reminder generator."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional


def _escape_ics_text(value: str) -> str:
    """Escape characters reserved by RFC 5545 text fields."""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def build_ics_reminder(
    title: str,
    interval_days: int,
    description: Optional[str] = None,
    start_from: Optional[date] = None,
) -> bytes:
    """Build a downloadable RFC 5545 all-day calendar reminder (.ics) in UTF-8 bytes."""
    clamped_days = max(1, min(int(interval_days), 730))
    anchor_date = start_from or date.today()
    due_date = anchor_date + timedelta(days=clamped_days)
    end_date = due_date + timedelta(days=1)

    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    uid = f"{uuid.uuid4()}@needcard.local"

    summary_text = _escape_ics_text(title.strip() or "Home maintenance check")
    body_text = _escape_ics_text(
        (description or "Reminder created with Need Card. Check condition and ask for an itemised quote if booking.")
        + "\n\nIndependent prototype. Not affiliated with Urban Company."
    )

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Need Card MVP//Home Fix Reminder//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{now_utc}",
        f"DTSTART;VALUE=DATE:{due_date.strftime('%Y%m%d')}",
        f"DTEND;VALUE=DATE:{end_date.strftime('%Y%m%d')}",
        f"SUMMARY:{summary_text}",
        f"DESCRIPTION:{body_text}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines).encode("utf-8")

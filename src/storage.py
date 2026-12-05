"""Client-side home log storage with non-blocking browser localStorage + session fallback."""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from typing import Any, Optional

from pydantic import BaseModel

from src.schemas import Category, NeedCard, Verdict

STORAGE_KEY = "need_card_home_log_v1"
MAX_LOG_ENTRIES = 25


class HomeLogEntry(BaseModel):
    """Single saved household job or check entry stored on the user's device."""

    id: str
    saved_at: str
    category: str
    summary: str
    verdict: str
    next_due_date: Optional[str] = None


def build_log_entry(
    summary: str,
    category: Category | str,
    verdict: Verdict | str = Verdict.BOOK_PROFESSIONAL,
    interval_days: Optional[int] = None,
) -> HomeLogEntry:
    """Create a normalized HomeLogEntry for today's date."""
    today = date.today()
    due: Optional[str] = None
    if interval_days and interval_days > 0:
        due = (today + timedelta(days=int(interval_days))).isoformat()

    cat_val = category.value if isinstance(category, Category) else str(category)
    verdict_val = verdict.value if isinstance(verdict, Verdict) else str(verdict)
    return HomeLogEntry(
        id=uuid.uuid4().hex[:10],
        saved_at=today.isoformat(),
        category=cat_val,
        summary=summary.strip()[:220],
        verdict=verdict_val,
        next_due_date=due,
    )


def entry_from_card(card: NeedCard, interval_days: Optional[int] = None) -> HomeLogEntry:
    """Create a HomeLogEntry directly from a rendered NeedCard."""
    chosen_interval = interval_days or card.calendar_interval_days
    return build_log_entry(
        summary=card.need_summary,
        category=card.category,
        verdict=card.verdict,
        interval_days=chosen_interval,
    )


def parse_log_entries(raw: Any) -> list[HomeLogEntry]:
    """Safely deserialize stored log JSON without ever raising to the UI."""
    if not raw:
        return []
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        if not isinstance(data, list):
            return []
        entries: list[HomeLogEntry] = []
        for item in data[:MAX_LOG_ENTRIES]:
            if isinstance(item, dict):
                entries.append(HomeLogEntry.model_validate(item))
        return entries
    except Exception:
        return []


def serialize_log_entries(entries: list[HomeLogEntry]) -> str:
    """Serialize up to MAX_LOG_ENTRIES entries to compact JSON."""
    trimmed = entries[:MAX_LOG_ENTRIES]
    return json.dumps([e.model_dump() for e in trimmed])


def _get_ls_component():
    """Return the underlying non-blocking CustomComponent (never the blocking LocalStorage class)."""
    try:
        from streamlit_local_storage import _st_local_storage

        return _st_local_storage
    except Exception:
        return None


class BrowserLogBridge:
    """Non-blocking wrapper around browser localStorage with session_state fallback."""

    def __init__(self) -> None:
        self._ls_fn = _get_ls_component()

    def load(self, session_state: dict) -> list[HomeLogEntry]:
        """Load entries from session_state, hydrating non-blockingly from localStorage."""
        entries: list[HomeLogEntry] = list(session_state.get("home_log", []))
        if self._ls_fn is not None:
            try:
                all_items = self._ls_fn(method="getAll", key="nc_ls_read", default={})
                if isinstance(all_items, dict) and STORAGE_KEY in all_items and not entries:
                    parsed = parse_log_entries(all_items.get(STORAGE_KEY))
                    if parsed:
                        entries = parsed
                        session_state["home_log"] = entries
            except Exception:
                pass
        session_state.setdefault("home_log", entries)
        return entries

    def save_entry(self, session_state: dict, entry: HomeLogEntry) -> list[HomeLogEntry]:
        """Prepend a new entry and persist to both session_state and localStorage."""
        current = list(session_state.get("home_log", []))
        updated = [entry] + current
        updated = updated[:MAX_LOG_ENTRIES]
        session_state["home_log"] = updated

        if self._ls_fn is not None:
            try:
                self._ls_fn(
                    method="setItem",
                    itemKey=STORAGE_KEY,
                    itemValue=serialize_log_entries(updated),
                    key=f"nc_ls_set_{entry.id}",
                )
            except Exception:
                pass
        return updated

    def reset(self, session_state: dict) -> None:
        """Clear all home log entries from session_state and localStorage."""
        session_state["home_log"] = []
        if self._ls_fn is not None:
            try:
                self._ls_fn(method="setItem", itemKey=STORAGE_KEY, itemValue="[]", key="nc_ls_reset")
            except Exception:
                pass

"""Privacy-safe event logging (event names only; zero user text, IPs, or PII)."""

from __future__ import annotations

import logging

ALLOWED_EVENTS: frozenset[str] = frozenset(
    {
        "card_shown",
        "summary_copied",
        "self_check_fixed",
        "self_check_failed",
        "not_comfortable",
        "helpful_yes",
        "helpful_no",
    }
)

_event_logger = logging.getLogger("need_card.events")


def log_event(event_name: str) -> None:
    """Log an allowed product event name without any user text, IP, or PII."""
    if event_name not in ALLOWED_EVENTS:
        raise ValueError(f"Unsupported event name: {event_name}")
    _event_logger.info("event=%s", event_name)

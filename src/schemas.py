"""Pydantic schemas and Anthropic tool definitions for the Need Card MVP."""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class Category(str, Enum):
    AC = "AC"
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    CLEANING = "cleaning"
    APPLIANCE = "appliance"
    PEST_CONTROL = "pest control"
    PAINTING = "painting"
    OTHER = "other"


class Urgency(str, Enum):
    NOW = "now"
    SOON = "soon"
    CAN_WAIT = "can_wait"


class Verdict(str, Enum):
    NO_SERVICE_NEEDED = "no_service_needed"
    SELF_CHECK_FIRST = "self_check_first"
    BOOK_PROFESSIONAL = "book_professional"
    URGENT_PROFESSIONAL = "urgent_professional"


class ConfidenceLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ConfidenceAssessment(BaseModel):
    """Confidence rating plus one line on what would change the answer."""

    level: ConfidenceLevel
    what_would_change: str = Field(
        ...,
        min_length=4,
        max_length=240,
        description="One concise line on what new detail would change this answer.",
    )


class QuoteChecklist(BaseModel):
    """Items an itemised quote from any provider should cover."""

    visit_charge: str = Field(
        default="Confirm inspection/visit fee and whether it adjusts into the final bill."
    )
    labour: str = Field(
        default="Ask for itemised labour cost before work begins."
    )
    parts: str = Field(
        default="Confirm whether parts are extra, their exact item cost, and whether they are new."
    )
    warranty: str = Field(
        default="Ask for the warranty period on both parts and workmanship in writing."
    )
    time_estimate: str = Field(
        default="Ask how long the job is expected to take."
    )
    scope_change_rule: str = Field(
        default="Confirm they will get your approval before doing or charging for extra work found mid-job."
    )


class FollowUpOption(BaseModel):
    """Plain-language clickable option for a follow-up question."""

    label: str = Field(..., min_length=1, max_length=60)
    hint: Optional[str] = Field(default=None, max_length=120)


PLAIN_LANGUAGE_SOUND_OPTIONS: tuple[FollowUpOption, ...] = (
    FollowUpOption(label="Rattle", hint="like loose pebbles in a tin"),
    FollowUpOption(label="Hum", hint="a steady drone"),
    FollowUpOption(label="Hiss", hint="like air escaping"),
    FollowUpOption(label="Gurgle", hint="like water bubbling"),
    FollowUpOption(label="Grinding", hint="like metal scraping"),
    FollowUpOption(label="I can't tell", hint=None),
)


class NeedCard(BaseModel):
    """Structured Need Card rendered to the customer."""

    need_summary: str = Field(..., min_length=4, max_length=260)
    category: Category
    urgency: Urgency
    verdict: Verdict
    first_checks: list[str] = Field(default_factory=list, max_length=3)
    provider_brief: Optional[str] = Field(default=None, max_length=800)
    quote_checklist: Optional[QuoteChecklist] = None
    questions_to_ask: list[str] = Field(default_factory=list, max_length=5)
    safety_note: Optional[str] = Field(default=None, max_length=500)
    confidence: ConfidenceAssessment
    follow_up_question: Optional[str] = Field(default=None, max_length=240)
    follow_up_options: list[FollowUpOption] = Field(default_factory=list, max_length=6)

    # Client-side action flags & UI state metadata
    suggest_log_service: bool = False
    suggest_export_calendar: bool = False
    calendar_interval_days: Optional[int] = Field(default=None, ge=1, le=730)
    calendar_title: Optional[str] = Field(default=None, max_length=120)
    declined_self_check: bool = False
    self_check_failed: bool = False

    @field_validator("follow_up_question", "safety_note", "calendar_title", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: Any) -> Optional[str]:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    @field_validator("first_checks", mode="before")
    @classmethod
    def _clean_up_to_three(cls, items: Any) -> list[str]:
        if items is None or items == "":
            return []
        if isinstance(items, str):
            items = [items]
        if not isinstance(items, list):
            return []
        cleaned = [str(item).strip() for item in items if item is not None and str(item).strip()]
        return cleaned[:3]

    @field_validator("questions_to_ask", mode="before")
    @classmethod
    def _clean_up_to_five(cls, items: Any) -> list[str]:
        if items is None or items == "":
            return []
        if isinstance(items, str):
            items = [items]
        if not isinstance(items, list):
            return []
        cleaned = [str(item).strip() for item in items if item is not None and str(item).strip()]
        return cleaned[:5]

    @model_validator(mode="after")
    def _enforce_verdict_invariants(self) -> "NeedCard":
        # Safety rule: urgent_professional must never include DIY steps.
        if self.verdict == Verdict.URGENT_PROFESSIONAL:
            self.first_checks = []
            self.urgency = Urgency.NOW
            if not self.safety_note:
                self.safety_note = (
                    "Stop using the item or area right away and contact a licensed "
                    "professional or local emergency service."
                )

        # No-service verdict must not nudge booking artifacts.
        if self.verdict == Verdict.NO_SERVICE_NEEDED:
            self.provider_brief = None
            self.quote_checklist = None

        return self


NEUTRAL_PROVIDER_REQUEST = "Please diagnose the cause and explain it before any repair."

DEFAULT_PROVIDER_QUESTIONS: tuple[str, ...] = (
    "What is the visit charge, and does it adjust against the repair?",
    "Can you provide a written estimate before starting work?",
    "What warranty is included on parts and labour?",
    "What is the visit time window?",
    "What happens and do you confirm approval first if more work is found?",
)


def format_provider_brief(
    what_is_wrong: str,
    since_when: str = "Not stated",
    already_tried: str = "Not stated",
    what_to_check: str = NEUTRAL_PROVIDER_REQUEST,
) -> str:
    """Format the provider brief cleanly without inventing facts or steering diagnosis."""
    del what_to_check  # Never steer the provider's diagnosis toward specific repairs/parts.
    return (
        f"Issue: {what_is_wrong.strip()}\n"
        f"Since when: {since_when.strip() or 'Not stated'}\n"
        f"Already tried: {already_tried.strip() or 'Not stated'}\n"
        f"{NEUTRAL_PROVIDER_REQUEST}"
    )


# Category-level defaults for optional calendar reminders (in days)
RECURRING_CALENDAR_DEFAULTS: dict[Category, tuple[int, str]] = {
    Category.AC: (180, "AC filter & servicing check"),
    Category.PEST_CONTROL: (90, "Pest control follow-up check"),
    Category.APPLIANCE: (90, "Appliance filter & maintenance check"),
    Category.CLEANING: (90, "Home deep clean check-in"),
}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "triage_need",
        "description": (
            "Triage a household problem and produce the core Need Card fields. "
            "USE WHEN: a household need or symptom is described and a verdict is required. "
            "NEVER USE WHEN: the user only asks to export a calendar reminder, only logs a completed job "
            "with no triage needed, or sends an unrelated message with no household issue."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "need_summary": {
                    "type": "string",
                    "description": "One plain line describing the likely problem with honest uncertainty.",
                },
                "category": {
                    "type": "string",
                    "enum": [c.value for c in Category],
                },
                "urgency": {
                    "type": "string",
                    "enum": [u.value for u in Urgency],
                },
                "verdict": {
                    "type": "string",
                    "enum": [v.value for v in Verdict],
                },
                "first_checks": {
                    "type": "array",
                    "items": {"type": "string"},
                    "maxItems": 3,
                    "description": "Up to 3 safe DIY steps. MUST be [] when verdict is urgent_professional.",
                },
                "questions_to_ask": {
                    "type": "array",
                    "items": {"type": "string"},
                    "maxItems": 5,
                    "description": (
                        "Questions for the customer to ask a provider: visit charge and whether it adjusts "
                        "against the repair, a written estimate before work, warranty on parts and labour, "
                        "the visit time window, and what happens if more work is found. Never include "
                        "symptom/diagnostic questions for the customer. Empty [] if no_service_needed."
                    ),
                },
                "safety_note": {
                    "type": "string",
                    "description": "Omit if no safety risk. Mandatory for urgent_professional.",
                },
                "confidence": {
                    "type": "object",
                    "properties": {
                        "level": {
                            "type": "string",
                            "enum": [c.value for c in ConfidenceLevel],
                        },
                        "what_would_change": {
                            "type": "string",
                            "description": "One line on what detail would change this answer.",
                        },
                    },
                    "required": ["level", "what_would_change"],
                },
                "follow_up_question": {
                    "type": "string",
                    "description": "Omit unless input is too vague and allow_follow_up is true; max ONE short question.",
                },
                "follow_up_options": {
                    "type": "array",
                    "maxItems": 6,
                    "description": "Optional clickable choices when follow_up_question asks to clarify something like a sound.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string"},
                            "hint": {"type": "string"},
                        },
                        "required": ["label"],
                    },
                },
            },
            "required": [
                "need_summary",
                "category",
                "urgency",
                "verdict",
                "first_checks",
                "questions_to_ask",
                "confidence",
            ],
        },
    },
    {
        "name": "build_provider_brief",
        "description": (
            "Build a short, neutral, paste-ready summary for any provider or booking app. "
            "USE WHEN: verdict is book_professional or urgent_professional (call in the same turn as triage_need). "
            "NEVER USE WHEN: verdict is no_service_needed, or for pure self-check cases."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "what_is_wrong": {"type": "string"},
                "since_when": {
                    "type": "string",
                    "description": "Exact timing stated by the customer, or 'Not stated' if not mentioned.",
                },
                "already_tried": {
                    "type": "string",
                    "description": "Only steps the customer explicitly stated they tried, or 'Not stated' if none.",
                },
                "what_to_check": {
                    "type": "string",
                    "description": "Neutral inspection request; never name specific repairs or upsell parts.",
                },
            },
            "required": ["what_is_wrong", "since_when", "already_tried", "what_to_check"],
        },
    },
    {
        "name": "quote_checklist",
        "description": (
            "Provide an itemised quote checklist for a likely professional visit. "
            "USE WHEN: a professional visit is likely (book_professional or urgent_professional). "
            "NEVER USE WHEN: the need is a pure self-check or no_service_needed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "visit_charge": {"type": "string"},
                "labour": {"type": "string"},
                "parts": {"type": "string"},
                "warranty": {"type": "string"},
                "time_estimate": {"type": "string"},
                "scope_change_rule": {"type": "string"},
            },
            "required": [
                "visit_charge",
                "labour",
                "parts",
                "warranty",
                "time_estimate",
                "scope_change_rule",
            ],
        },
    },
    {
        "name": "log_service",
        "description": (
            "Prepare a completed household job entry for the user's browser home log. "
            "USE WHEN: the user explicitly asks to save or log a completed job and gives job details. "
            "NEVER USE WHEN: no job details were given or the user has not asked to log a completed job."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": [c.value for c in Category]},
                "summary": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": ["category", "summary"],
        },
    },
    {
        "name": "export_calendar",
        "description": (
            "Prepare a downloadable .ics calendar reminder for a household maintenance due date. "
            "USE WHEN: the user asks for a reminder and gives or accepts an interval in days. "
            "NEVER USE WHEN: the user has not asked for a reminder."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short reminder title."},
                "interval_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 730,
                    "description": "Days from today until the reminder.",
                },
                "notes": {"type": "string"},
            },
            "required": ["title", "interval_days"],
        },
    },
]

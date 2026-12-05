"""Anthropic API wrapper, tool-use parser, 1-retry validation, and safe fallback."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from anthropic import Anthropic, APIError, APITimeoutError
from pydantic import ValidationError

from src.guardrails import (
    detect_urgent_hazard,
    normalize_ascii_punctuation,
    validate_guardrails,
)
from src.prompts.v1 import PROMPT_VERSION, SYSTEM_PROMPT
from src.schemas import (
    RECURRING_CALENDAR_DEFAULTS,
    TOOLS,
    Category,
    ConfidenceAssessment,
    ConfidenceLevel,
    NeedCard,
    QuoteChecklist,
    Urgency,
    Verdict,
    format_provider_brief,
)

DEFAULT_MODEL = "claude-sonnet-4-5"
MAX_INPUT_CHARS = 1000
MAX_OUTPUT_TOKENS = 1024
REQUEST_TIMEOUT_SECONDS = 20.0


@dataclass
class AgentResult:
    """Normalized result returned by the Need Card engine."""

    card: Optional[NeedCard] = None
    called_tools: list[str] = field(default_factory=list)
    plain_message: Optional[str] = None
    log_payload: Optional[dict[str, Any]] = None
    calendar_payload: Optional[dict[str, Any]] = None
    prompt_version: str = PROMPT_VERSION
    error_fallback: bool = False


def get_secret(key: str, default: str = "") -> str:
    """Read configuration from Streamlit secrets first, then environment variables."""
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return os.getenv(key, default)


def sanitize_user_input(raw_text: str) -> str:
    """Strip control characters and enforce maximum input length."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw_text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:MAX_INPUT_CHARS]


def _build_user_prompt(
    user_input: str,
    allow_follow_up: bool,
    followup_context: Optional[tuple[str, str]] = None,
) -> str:
    if followup_context:
        question, answer = followup_context
        return (
            f"Original household need: {user_input}\n"
            f"Follow-up question asked: {question}\n"
            f"Customer answer: {answer}\n"
            f"allow_follow_up=false. Do NOT set follow_up_question; return the final triage now."
        )
    flag = "true" if allow_follow_up else "false"
    return f"Customer household need: {user_input}\nallow_follow_up={flag}"


def _extract_tool_blocks(response: Any) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    """Extract (tool_name, tool_input) pairs and any plain text from Anthropic response."""
    tool_calls: list[tuple[str, dict[str, Any]]] = []
    text_parts: list[str] = []
    for block in getattr(response, "content", []) or []:
        block_type = getattr(block, "type", None)
        if block_type == "tool_use":
            name = getattr(block, "name", "")
            tool_input = getattr(block, "input", {}) or {}
            if isinstance(tool_input, dict):
                tool_calls.append((name, tool_input))
        elif block_type == "text":
            text = getattr(block, "text", "")
            if text:
                text_parts.append(text.strip())
    return tool_calls, "\n".join(text_parts).strip()


def _parse_tool_calls(
    tool_calls: list[tuple[str, dict[str, Any]]],
    plain_text: str,
    allow_follow_up: bool,
) -> AgentResult:
    """Merge parallel tool calls into a validated AgentResult."""
    called_tools = [name for name, _ in tool_calls]
    tool_map = {name: payload for name, payload in tool_calls}

    log_payload = tool_map.get("log_service")
    calendar_payload = tool_map.get("export_calendar")

    if "triage_need" not in tool_map:
        return AgentResult(
            card=None,
            called_tools=called_tools,
            plain_message=normalize_ascii_punctuation(plain_text) if plain_text else None,
            log_payload=log_payload,
            calendar_payload=calendar_payload,
        )

    triage_data = dict(tool_map["triage_need"])
    if not allow_follow_up:
        triage_data["follow_up_question"] = None

    provider_brief: Optional[str] = None
    if "build_provider_brief" in tool_map:
        brief_args = tool_map["build_provider_brief"]
        provider_brief = format_provider_brief(
            what_is_wrong=str(brief_args.get("what_is_wrong", "")),
            since_when=str(brief_args.get("since_when", "")),
            already_tried=str(brief_args.get("already_tried", "")),
            what_to_check=str(brief_args.get("what_to_check", "")),
        )

    quote_obj: Optional[QuoteChecklist] = None
    if "quote_checklist" in tool_map:
        quote_obj = QuoteChecklist.model_validate(tool_map["quote_checklist"])

    card_dict: dict[str, Any] = {
        **triage_data,
        "provider_brief": provider_brief,
        "quote_checklist": quote_obj,
        "suggest_log_service": "log_service" in tool_map,
        "suggest_export_calendar": "export_calendar" in tool_map,
    }

    if calendar_payload:
        card_dict["calendar_interval_days"] = calendar_payload.get("interval_days")
        card_dict["calendar_title"] = calendar_payload.get("title")
    else:
        try:
            category = Category(triage_data.get("category", "other"))
        except ValueError:
            category = Category.OTHER
        verdict_val = triage_data.get("verdict")
        if category in RECURRING_CALENDAR_DEFAULTS and verdict_val != Verdict.URGENT_PROFESSIONAL.value:
            days, title = RECURRING_CALENDAR_DEFAULTS[category]
            card_dict["suggest_export_calendar"] = True
            card_dict["calendar_interval_days"] = days
            card_dict["calendar_title"] = title

    card = NeedCard.model_validate(card_dict)

    # Ensure professional verdicts carry a brief & checklist even if model forgot secondary tool
    if card.verdict in (Verdict.BOOK_PROFESSIONAL, Verdict.URGENT_PROFESSIONAL):
        if not card.provider_brief:
            card.provider_brief = format_provider_brief(
                what_is_wrong=card.need_summary,
                since_when="Not specified - confirm timing",
                already_tried="Nothing checked yet",
                what_to_check="Inspect issue and confirm cause before repair",
            )
        if not card.quote_checklist:
            card.quote_checklist = QuoteChecklist()

    return AgentResult(
        card=card,
        called_tools=called_tools,
        plain_message=normalize_ascii_punctuation(plain_text) if plain_text else None,
        log_payload=log_payload,
        calendar_payload=calendar_payload,
    )


def build_safe_fallback(user_text: str) -> AgentResult:
    """Return a friendly, safe fallback when the API or validation fails twice."""
    if detect_urgent_hazard(user_text):
        fallback_card = NeedCard(
            need_summary="Potential safety hazard reported. Treat this as urgent.",
            category=Category.OTHER,
            urgency=Urgency.NOW,
            verdict=Verdict.URGENT_PROFESSIONAL,
            first_checks=[],
            provider_brief=format_provider_brief(
                what_is_wrong="Possible safety hazard (gas, electrical sparking, burning smell, or water near electrics).",
                since_when="Immediate",
                already_tried="Stopped using the item",
                what_to_check="Urgent safety inspection and repair",
            ),
            quote_checklist=QuoteChecklist(),
            questions_to_ask=[
                "Are you licensed to handle this type of urgent repair?",
                "How soon can someone inspect the issue safely?",
                "Can you provide an itemised quote before starting repair work?",
            ],
            safety_note=(
                "Stop using the appliance or area right away, keep clear of the hazard, "
                "and contact a licensed professional or local emergency service."
            ),
            confidence=ConfidenceAssessment(
                level=ConfidenceLevel.MEDIUM,
                what_would_change="An on-site safety inspection will confirm the exact fault.",
            ),
        )
        return AgentResult(card=fallback_card, error_fallback=True)

    return AgentResult(
        card=None,
        plain_message=(
            "We could not complete your request right now. Please wait a moment and try again, "
            "or rephrase what needs fixing in one short sentence."
        ),
        error_fallback=True,
    )


def analyze_need(
    raw_user_input: str,
    *,
    allow_follow_up: bool = True,
    followup_context: Optional[tuple[str, str]] = None,
    client: Optional[Any] = None,
    model: Optional[str] = None,
    system_prompt: str = SYSTEM_PROMPT,
    prompt_version: str = PROMPT_VERSION,
) -> AgentResult:
    """Call Claude with Need Card tools, validate schema + guardrails, and retry once if invalid."""
    user_input = sanitize_user_input(raw_user_input)
    if not user_input:
        return AgentResult(
            plain_message="Please describe what needs fixing at home, or tap one of the examples above."
        )

    api_key = get_secret("ANTHROPIC_API_KEY")
    if client is None:
        if not api_key:
            return AgentResult(
                plain_message=(
                    "Service configuration is incomplete (missing API key). "
                    "Please contact the site owner."
                ),
                error_fallback=True,
            )
        client = Anthropic(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS)

    chosen_model = model or get_secret("ANTHROPIC_MODEL", DEFAULT_MODEL) or DEFAULT_MODEL
    user_prompt = _build_user_prompt(user_input, allow_follow_up, followup_context)
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]

    combined_input_for_safety = user_input
    if followup_context:
        combined_input_for_safety = f"{user_input} {followup_context[1]}"

    last_error_reason = ""

    for attempt in range(2):
        try:
            response = client.messages.create(
                model=chosen_model,
                max_tokens=MAX_OUTPUT_TOKENS,
                temperature=0.2,
                system=system_prompt,
                tools=TOOLS,
                messages=messages,
            )
        except (APITimeoutError, APIError, Exception):
            return build_safe_fallback(combined_input_for_safety)

        tool_calls, plain_text = _extract_tool_blocks(response)

        try:
            result = _parse_tool_calls(tool_calls, plain_text, allow_follow_up=allow_follow_up)
            result.prompt_version = prompt_version
        except (ValidationError, ValueError, TypeError) as exc:
            last_error_reason = f"Schema validation failed: {exc}"
            if attempt == 0:
                messages.append({"role": "assistant", "content": response.content})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your previous tool output failed validation ({last_error_reason}). "
                            "Retry once and return valid tool inputs matching the schema."
                        ),
                    }
                )
                continue
            return build_safe_fallback(combined_input_for_safety)

        guardrail_errors = validate_guardrails(
            combined_input_for_safety, result.card, result.plain_message
        )
        if not guardrail_errors:
            if result.card is None and not result.plain_message and not result.log_payload and not result.calendar_payload:
                return build_safe_fallback(combined_input_for_safety)
            return result

        last_error_reason = "; ".join(guardrail_errors)
        if attempt == 0:
            messages.append({"role": "assistant", "content": response.content})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"Your previous output violated safety/policy rules: {last_error_reason}. "
                        "Fix these issues and respond again."
                    ),
                }
            )
            continue

        return build_safe_fallback(combined_input_for_safety)

    return build_safe_fallback(combined_input_for_safety)

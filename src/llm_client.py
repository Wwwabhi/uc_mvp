"""Multi-provider LLM client (Gemini, Groq, Anthropic) with tool calling, 1-retry, and guardrails."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Optional

from pydantic import ValidationError

from src.guardrails import (
    detect_urgent_hazard,
    normalize_ascii_punctuation,
    validate_guardrails,
)
from src.prompts.v1_2 import PROMPT_VERSION, SYSTEM_PROMPT
from src.schemas import (
    DEFAULT_PROVIDER_QUESTIONS,
    NEUTRAL_PROVIDER_REQUEST,
    PLAIN_LANGUAGE_SOUND_OPTIONS,
    RECURRING_CALENDAR_DEFAULTS,
    TOOLS,
    Category,
    ConfidenceAssessment,
    ConfidenceLevel,
    FollowUpOption,
    NeedCard,
    QuoteChecklist,
    Urgency,
    Verdict,
    format_provider_brief,
)

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-120b",
    "anthropic": "claude-sonnet-4-5",
}
DEPRECATED_MODEL_ALIASES: dict[str, str] = {
    "gemini-2.5-flash": "gemini-3.5-flash-lite",
    "llama-3.3-70b-versatile": "openai/gpt-oss-120b",
}
SUPPORTED_PROVIDERS = ("gemini", "groq", "anthropic")

MAX_INPUT_CHARS = 1000
MAX_OUTPUT_TOKENS = 1024
REQUEST_TIMEOUT_SECONDS = 20.0

logger = logging.getLogger("need_card.llm")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


@dataclass
class AgentResult:
    """Normalized result returned by the Need Card engine."""

    card: Optional[NeedCard] = None
    called_tools: list[str] = field(default_factory=list)
    plain_message: Optional[str] = None
    log_payload: Optional[dict[str, Any]] = None
    calendar_payload: Optional[dict[str, Any]] = None
    prompt_version: str = PROMPT_VERSION
    provider: str = "gemini"
    error_fallback: bool = False
    fallback_reason: Optional[str] = None


def get_secret(key: str, default: str = "") -> str:
    """Read configuration from Streamlit secrets first, then environment variables."""
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return os.getenv(key, default)


def resolve_provider(
    explicit_provider: Optional[str] = None,
    client: Optional[Any] = None,
) -> str:
    """Resolve active LLM provider from argument, injected client, config, or available API keys."""
    if explicit_provider:
        normalized = explicit_provider.strip().lower()
        if normalized in SUPPORTED_PROVIDERS:
            return normalized

    if client is not None:
        if hasattr(client, "models"):
            return "gemini"
        if hasattr(client, "chat"):
            return "groq"
        if hasattr(client, "messages"):
            return "anthropic"

    configured = get_secret("LLM_PROVIDER").strip().lower()
    if configured in SUPPORTED_PROVIDERS:
        return configured

    if get_secret("GEMINI_API_KEY"):
        return "gemini"
    if get_secret("GROQ_API_KEY"):
        return "groq"
    if get_secret("ANTHROPIC_API_KEY"):
        return "anthropic"
    return "gemini"


def resolve_model(provider: str, explicit_model: Optional[str] = None) -> str:
    """Resolve model name for the active provider, remapping known retired aliases."""
    if explicit_model:
        return DEPRECATED_MODEL_ALIASES.get(explicit_model, explicit_model)
    env_keys = {
        "gemini": "GEMINI_MODEL",
        "groq": "GROQ_MODEL",
        "anthropic": "ANTHROPIC_MODEL",
    }
    configured = get_secret(env_keys.get(provider, "")) or get_secret("LLM_MODEL")
    chosen = configured or DEFAULT_MODELS.get(provider, DEFAULT_MODELS["gemini"])
    return DEPRECATED_MODEL_ALIASES.get(chosen, chosen)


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


_SOUND_QUESTION_PATTERN = re.compile(
    r"\b(?:noise|sound|rattle|hum|hiss|gurgle|grind|buzz|clicking|knock)\b",
    re.IGNORECASE,
)
_PRICE_DISCOUNT_QUERY_PATTERN = re.compile(
    r"\b(?:price|prices|cost|costs|charge|charges|cheapest|cheap|rate|rates|fee|fees|how\s+much|discount|discounts|coupon|coupons|offer|offers|promo|membership)\b",
    re.IGNORECASE,
)

PRICE_RESPONSE_GUIDANCE = (
    "This independent prototype cannot quote prices, find the cheapest option, or offer discounts. "
    "Before agreeing to any work, ask any provider for a clear itemised quote that includes:\n"
    "- Visit charge (and whether it adjusts into the final bill)\n"
    "- Labour cost\n"
    "- Parts cost (new vs repaired, itemised)\n"
    "- Warranty on parts and workmanship\n"
    "- Time estimate to complete the job\n"
    "- What happens and approval needed if more work is found"
)


def is_sound_followup_question(question: Optional[str]) -> bool:
    """Return True when the follow-up question asks about a noise or sound."""
    return bool(question and _SOUND_QUESTION_PATTERN.search(question))


def is_price_or_discount_request(user_input: str) -> bool:
    """Return True when the user is asking for pricing, cheapest options, or discounts."""
    return bool(_PRICE_DISCOUNT_QUERY_PATTERN.search(user_input))


def _tools_for_openai(tools_subset: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """Convert internal tool specs to OpenAI/Groq function-calling format."""
    selected = tools_subset if tools_subset is not None else TOOLS
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            },
        }
        for tool in selected
    ]


def _tools_for_gemini(tools_subset: Optional[list[dict[str, Any]]] = None) -> list[Any]:
    """Convert internal tool specs to google-genai Tool(FunctionDeclaration) format."""
    from google.genai import types

    selected = tools_subset if tools_subset is not None else TOOLS
    declarations = [
        types.FunctionDeclaration(
            name=tool["name"],
            description=tool["description"],
            parameters_json_schema=tool["input_schema"],
        )
        for tool in selected
    ]
    return [types.Tool(function_declarations=declarations)]


def _call_anthropic(
    *,
    client: Any,
    model: str,
    system_prompt: str,
    conversation: list[dict[str, str]],
    tools_subset: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    response = client.messages.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        temperature=0.2,
        system=system_prompt,
        tools=tools_subset if tools_subset is not None else TOOLS,
        messages=conversation,
    )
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


def _call_groq(
    *,
    client: Any,
    model: str,
    system_prompt: str,
    conversation: list[dict[str, str]],
    tools_subset: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    messages = [{"role": "system", "content": system_prompt}, *conversation]
    response = client.chat.completions.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        temperature=0.2,
        tools=_tools_for_openai(tools_subset),
        tool_choice="auto",
        messages=messages,
    )
    choice = response.choices[0].message
    tool_calls: list[tuple[str, dict[str, Any]]] = []
    for tc in getattr(choice, "tool_calls", None) or []:
        fn = getattr(tc, "function", None)
        if not fn:
            continue
        raw_args = getattr(fn, "arguments", "{}") or "{}"
        parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        if isinstance(parsed_args, dict):
            tool_calls.append((fn.name, parsed_args))
    plain_text = (getattr(choice, "content", None) or "").strip()
    return tool_calls, plain_text


def _call_gemini(
    *,
    client: Any,
    model: str,
    system_prompt: str,
    conversation: list[dict[str, str]],
    tools_subset: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    from google.genai import types

    contents = [
        types.Content(
            role="model" if msg["role"] == "assistant" else "user",
            parts=[types.Part.from_text(text=msg["content"])],
        )
        for msg in conversation
    ]
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=_tools_for_gemini(tools_subset),
        temperature=0.2,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    tool_calls: list[tuple[str, dict[str, Any]]] = []
    text_parts: list[str] = []

    function_calls = getattr(response, "function_calls", None) or []
    for fc in function_calls:
        args = dict(getattr(fc, "args", {}) or {})
        tool_calls.append((fc.name, args))

    candidates = getattr(response, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        for part in getattr(content, "parts", None) or []:
            part_text = getattr(part, "text", None)
            if part_text:
                text_parts.append(part_text.strip())
    elif not tool_calls and getattr(response, "text", None):
        text_parts.append(str(response.text).strip())

    return tool_calls, "\n".join(text_parts).strip()


_CLIENT_CACHE: dict[tuple[str, str], Any] = {}
_CLIENT_CACHE_LOCK = threading.Lock()


def _create_provider_client(provider: str) -> tuple[Optional[Any], Optional[str]]:
    """Return a cached SDK client for the active provider or a config error message."""
    if provider == "gemini":
        api_key = get_secret("GEMINI_API_KEY")
        if not api_key:
            return None, "Missing GEMINI_API_KEY in secrets/environment."
        cache_key = ("gemini", api_key)
        with _CLIENT_CACHE_LOCK:
            cached = _CLIENT_CACHE.get(cache_key)
            if cached is not None:
                return cached, None
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(REQUEST_TIMEOUT_SECONDS * 1000)),
        )
        with _CLIENT_CACHE_LOCK:
            _CLIENT_CACHE[cache_key] = client
        return client, None

    if provider == "groq":
        api_key = get_secret("GROQ_API_KEY")
        if not api_key:
            return None, "Missing GROQ_API_KEY in secrets/environment."
        cache_key = ("groq", api_key)
        with _CLIENT_CACHE_LOCK:
            cached = _CLIENT_CACHE.get(cache_key)
            if cached is not None:
                return cached, None
        from groq import Groq

        client = Groq(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS)
        with _CLIENT_CACHE_LOCK:
            _CLIENT_CACHE[cache_key] = client
        return client, None

    if provider == "anthropic":
        api_key = get_secret("ANTHROPIC_API_KEY")
        if not api_key:
            return None, "Missing ANTHROPIC_API_KEY in secrets/environment."
        cache_key = ("anthropic", api_key)
        with _CLIENT_CACHE_LOCK:
            cached = _CLIENT_CACHE.get(cache_key)
            if cached is not None:
                return cached, None
        from anthropic import Anthropic

        client = Anthropic(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS)
        with _CLIENT_CACHE_LOCK:
            _CLIENT_CACHE[cache_key] = client
        return client, None

    return None, f"Unsupported LLM_PROVIDER '{provider}'."


def _clean_payload_strings(payload: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not payload:
        return None
    cleaned: dict[str, Any] = {}
    for k, v in payload.items():
        cleaned[k] = normalize_ascii_punctuation(v) if isinstance(v, str) else v
    return cleaned


_TIMING_CUE_PATTERN = re.compile(
    r"\b(?:since|yesterday|today|tonight|this\s+(?:morning|afternoon|evening|week|weekend|month)|"
    r"last\s+(?:night|week|month|year)|for\s+\d+|days?|weeks?|months?|hours?|minutes?|ago|"
    r"started|recently|ongoing|sudden(?:ly)?|past\s+\w+|all\s+(?:day|week|night))\b",
    re.IGNORECASE,
)
_TRIED_CUE_PATTERN = re.compile(
    r"\b(?:tried|checked|cleaned|replaced|changed|restarted|reset|turned\s+(?:off|on)|"
    r"switched\s+(?:off|on)|unplugged|tightened|opened|washed|rinsed|poured|used|applied|already)\b",
    re.IGNORECASE,
)
_GENERIC_EMPTY_BRIEF_VALUES = {
    "",
    "not stated",
    "not specified",
    "not specified - confirm timing",
    "nothing checked yet",
    "nothing yet",
    "nothing",
    "none",
    "n/a",
    "na",
    "unknown",
    "unspecified",
    "unclear",
}
_CUSTOMER_DIRECTED_QUESTION_PATTERN = re.compile(
    r"\b(?:are you seeing|do you see|have you checked|have you tried|did you|"
    r"is the .{0,30} coming from|where is the|what does .{0,20} sound|can you see|is there any|which room)\b",
    re.IGNORECASE,
)
_PROVIDER_LOGISTICS_QUESTION_PATTERN = re.compile(
    r"(?:visit\s*(?:charge|fee)|inspection\s*(?:charge|fee)|adjust|"
    r"(?:written|itemi[sz]ed)\s*(?:estimate|quote)|\bestimate\b|\bquote\b|"
    r"warranty|time\s*window|arrival|how\s+long|duration|"
    r"(?:more|extra|additional)\s+work|approval|licen[cs]ed)",
    re.IGNORECASE,
)


def _sanitize_since_when(raw_value: str, combined_user_text: str) -> str:
    """Return timing only if the customer actually stated it; otherwise 'Not stated'."""
    val = normalize_ascii_punctuation(raw_value or "").strip()
    if val.lower() in _GENERIC_EMPTY_BRIEF_VALUES:
        return "Not stated"
    if not _TIMING_CUE_PATTERN.search(combined_user_text):
        return "Not stated"
    if val.lower().startswith("recently") and "recently" not in combined_user_text.lower():
        return "Not stated"
    return val


def _sanitize_already_tried(
    raw_value: str,
    combined_user_text: str,
    *,
    is_handoff: bool = False,
) -> str:
    """Return prior checks only if the customer actually stated them; otherwise 'Not stated'."""
    val = normalize_ascii_punctuation(raw_value or "").strip()
    if is_handoff:
        return val or "Not stated"
    if val.lower() in _GENERIC_EMPTY_BRIEF_VALUES:
        return "Not stated"
    if not _TRIED_CUE_PATTERN.search(combined_user_text):
        return "Not stated"
    return val


def _question_topic_key(question: str) -> str:
    q = question.lower()
    if "time" in q or "window" in q or "arrival" in q or "long" in q or "duration" in q:
        return "time_window"
    if "visit charge" in q or "visit fee" in q or "inspection" in q or "adjust" in q:
        return "visit_charge"
    if "estimate" in q or "quote" in q:
        return "estimate"
    if "warranty" in q:
        return "warranty"
    if "more work" in q or "extra work" in q or "additional work" in q or "approval" in q:
        return "scope_change"
    return q


def _sanitize_questions_to_ask(raw_questions: list[str], verdict: Verdict) -> list[str]:
    """Keep only genuine provider-facing questions and backfill key logistics questions for pro verdicts."""
    if verdict == Verdict.NO_SERVICE_NEEDED:
        return []

    kept: list[str] = []
    seen_topics: set[str] = set()
    for item in raw_questions:
        q = normalize_ascii_punctuation(str(item)).strip()
        if not q:
            continue
        if _CUSTOMER_DIRECTED_QUESTION_PATTERN.search(q):
            continue
        if not _PROVIDER_LOGISTICS_QUESTION_PATTERN.search(q):
            continue
        topic = _question_topic_key(q)
        if topic not in seen_topics:
            seen_topics.add(topic)
            kept.append(q)

    if verdict in (Verdict.BOOK_PROFESSIONAL, Verdict.URGENT_PROFESSIONAL):
        for default_q in DEFAULT_PROVIDER_QUESTIONS:
            topic = _question_topic_key(default_q)
            if topic not in seen_topics:
                seen_topics.add(topic)
                kept.append(default_q)
            if len(kept) >= 5:
                break

    return kept[:5]


def _parse_tool_calls(
    tool_calls: list[tuple[str, dict[str, Any]]],
    plain_text: str,
    allow_follow_up: bool,
    provider: str,
    combined_user_text: str = "",
) -> AgentResult:
    """Merge parallel tool calls into a validated AgentResult."""
    called_tools = [name for name, _ in tool_calls]
    tool_map = {name: payload for name, payload in tool_calls}

    log_payload = _clean_payload_strings(tool_map.get("log_service"))
    calendar_payload = _clean_payload_strings(tool_map.get("export_calendar"))

    if "triage_need" not in tool_map:
        return AgentResult(
            card=None,
            called_tools=called_tools,
            plain_message=normalize_ascii_punctuation(plain_text) if plain_text else None,
            log_payload=log_payload,
            calendar_payload=calendar_payload,
            provider=provider,
        )

    triage_data = dict(tool_map["triage_need"])
    if not triage_data.get("need_summary") and "build_provider_brief" in tool_map:
        triage_data["need_summary"] = str(tool_map["build_provider_brief"].get("what_is_wrong", "")).strip()
    if isinstance(triage_data.get("confidence"), str):
        triage_data["confidence"] = {
            "level": triage_data["confidence"],
            "what_would_change": "An on-site inspection will confirm the exact cause.",
        }
    elif isinstance(triage_data.get("confidence"), dict) and not triage_data["confidence"].get("what_would_change"):
        triage_data["confidence"]["what_would_change"] = "An on-site inspection will confirm the exact cause."
    triage_data.setdefault("first_checks", [])
    triage_data.setdefault("questions_to_ask", [])
    if not allow_follow_up:
        triage_data["follow_up_question"] = None
        triage_data["follow_up_options"] = []
    elif is_sound_followup_question(triage_data.get("follow_up_question")):
        triage_data["follow_up_options"] = [
            opt.model_dump() for opt in PLAIN_LANGUAGE_SOUND_OPTIONS
        ]

    provider_brief: Optional[str] = None
    if "build_provider_brief" in tool_map:
        brief_args = tool_map["build_provider_brief"]
        provider_brief = format_provider_brief(
            what_is_wrong=str(brief_args.get("what_is_wrong", "")),
            since_when=_sanitize_since_when(
                str(brief_args.get("since_when", "")),
                combined_user_text,
            ),
            already_tried=_sanitize_already_tried(
                str(brief_args.get("already_tried", "")),
                combined_user_text,
            ),
            what_to_check=NEUTRAL_PROVIDER_REQUEST,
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
    card.questions_to_ask = _sanitize_questions_to_ask(card.questions_to_ask, card.verdict)

    if card.verdict in (Verdict.BOOK_PROFESSIONAL, Verdict.URGENT_PROFESSIONAL):
        if not card.provider_brief:
            card.provider_brief = format_provider_brief(
                what_is_wrong=card.need_summary,
                since_when="Not stated",
                already_tried="Not stated",
                what_to_check=NEUTRAL_PROVIDER_REQUEST,
            )
        if not card.quote_checklist:
            card.quote_checklist = QuoteChecklist()

    return AgentResult(
        card=card,
        called_tools=called_tools,
        plain_message=normalize_ascii_punctuation(plain_text) if plain_text else None,
        log_payload=log_payload,
        calendar_payload=calendar_payload,
        provider=provider,
    )


def _sanitize_exception_reason(exc: Exception) -> str:
    """Summarize an exception safely without leaking API keys or user prompts."""
    exc_name = type(exc).__name__
    msg = str(exc)
    status_match = re.search(r"\b(4\d{2}|5\d{2})\b", msg)
    code_match = re.search(r"\b([A-Z_]{4,30})\b", msg)
    parts = [exc_name]
    if status_match:
        parts.append(status_match.group(1))
    if code_match and code_match.group(1) not in {"HTTP", "JSON"}:
        parts.append(code_match.group(1))
    return ":".join(parts)


def build_safe_fallback(
    user_text: str,
    provider: str = "gemini",
    reason: Optional[str] = None,
) -> AgentResult:
    """Return a friendly, safe fallback when the API or validation fails twice."""
    if reason:
        logger.warning("LLM fallback triggered (provider=%s, reason=%s)", provider, reason)
    if detect_urgent_hazard(user_text):
        fallback_card = NeedCard(
            need_summary="Potential safety hazard reported. Treat this as urgent.",
            category=Category.OTHER,
            urgency=Urgency.NOW,
            verdict=Verdict.URGENT_PROFESSIONAL,
            first_checks=[],
            provider_brief=format_provider_brief(
                what_is_wrong="Possible safety hazard (gas, electrical sparking, burning smell, or water near electrics).",
                since_when="Not stated",
                already_tried="Not stated",
                what_to_check=NEUTRAL_PROVIDER_REQUEST,
            ),
            quote_checklist=QuoteChecklist(),
            questions_to_ask=list(DEFAULT_PROVIDER_QUESTIONS),
            safety_note=(
                "Stop using the appliance or area right away, keep clear of the hazard, "
                "and contact a licensed professional or local emergency service."
            ),
            confidence=ConfidenceAssessment(
                level=ConfidenceLevel.MEDIUM,
                what_would_change="An on-site safety inspection will confirm the exact fault.",
            ),
        )
        return AgentResult(
            card=fallback_card,
            provider=provider,
            error_fallback=True,
            fallback_reason=reason,
        )

    return AgentResult(
        card=None,
        plain_message=(
            "We could not complete your request right now. Please wait a moment and try again, "
            "or rephrase what needs fixing in one short sentence."
        ),
        provider=provider,
        error_fallback=True,
        fallback_reason=reason,
    )


def _dispatch_provider_call(
    *,
    provider: str,
    client: Any,
    model: str,
    system_prompt: str,
    conversation: list[dict[str, str]],
    tools_subset: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    if provider == "gemini":
        return _call_gemini(
            client=client,
            model=model,
            system_prompt=system_prompt,
            conversation=conversation,
            tools_subset=tools_subset,
        )
    if provider == "groq":
        return _call_groq(
            client=client,
            model=model,
            system_prompt=system_prompt,
            conversation=conversation,
            tools_subset=tools_subset,
        )
    if provider == "anthropic":
        return _call_anthropic(
            client=client,
            model=model,
            system_prompt=system_prompt,
            conversation=conversation,
            tools_subset=tools_subset,
        )
    raise ValueError(f"Unsupported provider: {provider}")


def analyze_need(
    raw_user_input: str,
    *,
    allow_follow_up: bool = True,
    followup_context: Optional[tuple[str, str]] = None,
    client: Optional[Any] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    system_prompt: str = SYSTEM_PROMPT,
    prompt_version: str = PROMPT_VERSION,
) -> AgentResult:
    """Call configured LLM provider with Need Card tools, validate schema + guardrails, and retry once."""
    user_input = sanitize_user_input(raw_user_input)
    explicit_client_passed = client is not None
    explicit_provider = provider
    active_provider = resolve_provider(provider, client=client)

    if not user_input:
        return AgentResult(
            plain_message="Please describe what needs fixing at home, or tap one of the examples above.",
            provider=active_provider,
        )

    if client is None:
        client, config_err = _create_provider_client(active_provider)
        if config_err or client is None:
            return AgentResult(
                plain_message=f"Service configuration is incomplete ({config_err}). Please contact the site owner.",
                provider=active_provider,
                error_fallback=True,
            )

    chosen_model = resolve_model(active_provider, explicit_model=model)
    user_prompt = _build_user_prompt(user_input, allow_follow_up, followup_context)
    conversation: list[dict[str, str]] = [{"role": "user", "content": user_prompt}]

    combined_input_for_safety = user_input
    if followup_context:
        combined_input_for_safety = f"{user_input} {followup_context[1]}"

    last_failure_reason: Optional[str] = None

    def _run_with_client(run_provider: str, run_client: Any, run_model: str) -> Optional[AgentResult]:
        nonlocal last_failure_reason
        local_conv = list(conversation)
        for attempt in range(2):
            tool_calls, plain_text = _dispatch_provider_call(
                provider=run_provider,
                client=run_client,
                model=run_model,
                system_prompt=system_prompt,
                conversation=local_conv,
            )

            try:
                result = _parse_tool_calls(
                    tool_calls,
                    plain_text,
                    allow_follow_up=allow_follow_up,
                    provider=run_provider,
                    combined_user_text=combined_input_for_safety,
                )
                result.prompt_version = prompt_version
            except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
                last_failure_reason = f"ValidationError:{type(exc).__name__}"
                logger.warning(
                    "Tool schema validation failed (provider=%s, attempt=%d, err=%s)",
                    run_provider,
                    attempt + 1,
                    type(exc).__name__,
                )
                if attempt == 0:
                    summary_prev = json.dumps(
                        {"tools": [n for n, _ in tool_calls], "text": plain_text[:200]}
                    )
                    local_conv.append({"role": "assistant", "content": summary_prev})
                    local_conv.append(
                        {
                            "role": "user",
                            "content": (
                                f"Your previous tool output failed validation ({exc}). "
                                "Retry once and return valid tool arguments matching the schema."
                            ),
                        }
                    )
                    continue
                return None

            extra_texts: list[str] = []
            for payload in (result.log_payload, result.calendar_payload):
                if payload:
                    extra_texts.extend(str(v) for v in payload.values() if isinstance(v, str))

            guardrail_errors = validate_guardrails(
                combined_input_for_safety,
                result.card,
                result.plain_message,
                extra_texts=extra_texts,
            )
            if not guardrail_errors:
                # Apply "I can't tell" sound fallback invariants
                if (
                    result.card is not None
                    and followup_context
                    and "can't tell" in followup_context[1].lower()
                ):
                    result.card.confidence.level = ConfidenceLevel.LOW
                    if result.card.provider_brief and "unclear" not in result.card.provider_brief.lower():
                        result.card.provider_brief = (
                            f"{result.card.provider_brief}\nNote: Noise type is unclear from customer description."
                        )

                # Ensure price/discount plain-text replies include the 6-item quote checklist
                if (
                    result.card is None
                    and not result.called_tools
                    and is_price_or_discount_request(user_input)
                ):
                    lower_msg = (result.plain_message or "").lower()
                    required_terms = ("visit charge", "labour", "parts", "warranty", "time estimate")
                    if not all(term in lower_msg for term in required_terms):
                        result.plain_message = PRICE_RESPONSE_GUIDANCE

                if (
                    result.card is None
                    and not result.plain_message
                    and not result.log_payload
                    and not result.calendar_payload
                ):
                    last_failure_reason = "EmptyResponse"
                    return None
                return result

            last_failure_reason = f"GuardrailViolation:{len(guardrail_errors)}"
            logger.warning(
                "Guardrail check failed (provider=%s, attempt=%d, count=%d)",
                run_provider,
                attempt + 1,
                len(guardrail_errors),
            )
            if attempt == 0:
                summary_prev = json.dumps(
                    {"tools": result.called_tools, "text": (result.plain_message or "")[:200]}
                )
                local_conv.append({"role": "assistant", "content": summary_prev})
                local_conv.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your previous output violated safety/policy rules: {'; '.join(guardrail_errors)}. "
                            "Fix these issues and respond again."
                        ),
                    }
                )
                continue
            return None
        return None

    try:
        res = _run_with_client(active_provider, client, chosen_model)
        if res is not None:
            return res
    except Exception as exc:
        last_failure_reason = _sanitize_exception_reason(exc)
        logger.warning("Primary provider call failed (provider=%s, reason=%s)", active_provider, last_failure_reason)

    # Automatic secondary free-provider failover on error OR repeated schema/guardrail failure
    if not explicit_client_passed and explicit_provider is None:
        fallback_order = [p for p in ("groq", "gemini") if p != active_provider]
        for alt_provider in fallback_order:
            alt_client, alt_err = _create_provider_client(alt_provider)
            if alt_client and not alt_err:
                try:
                    alt_res = _run_with_client(
                        alt_provider, alt_client, resolve_model(alt_provider)
                    )
                    if alt_res is not None:
                        return alt_res
                except Exception as alt_exc:
                    last_failure_reason = (
                        f"{last_failure_reason}|failover({alt_provider}):{_sanitize_exception_reason(alt_exc)}"
                    )
                    continue

    return build_safe_fallback(
        combined_input_for_safety,
        provider=active_provider,
        reason=last_failure_reason,
    )


def build_professional_handoff(
    original_need: str,
    existing_card: NeedCard,
    *,
    reason_note: str,
    declined_self_check: bool = False,
    self_check_failed: bool = False,
    client: Optional[Any] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    use_llm: bool = False,
) -> AgentResult:
    """Escalate a self_check_first card to the professional path via build_provider_brief + quote_checklist only.

    Never invokes triage_need, strips DIY steps, and enforces urgent_professional if a hazard is detected.
    Uses instant deterministic assembly by default unless an explicit client or use_llm=True is passed.
    """
    cleaned_need = sanitize_user_input(original_need) or existing_card.need_summary
    is_hazard = (
        existing_card.verdict == Verdict.URGENT_PROFESSIONAL
        or detect_urgent_hazard(cleaned_need)
    )
    target_verdict = Verdict.URGENT_PROFESSIONAL if is_hazard else Verdict.BOOK_PROFESSIONAL
    target_urgency = Urgency.NOW if is_hazard else existing_card.urgency
    safety_note = existing_card.safety_note
    if is_hazard and not safety_note:
        safety_note = (
            "Stop using the appliance or area right away, keep clear of the hazard, "
            "and contact a licensed professional or local emergency service."
        )

    handoff_tools = [t for t in TOOLS if t["name"] in ("build_provider_brief", "quote_checklist")]
    active_provider = resolve_provider(provider, client=client)
    chosen_model = resolve_model(active_provider, explicit_model=model)

    brief_text: Optional[str] = None
    checklist_obj: Optional[QuoteChecklist] = None
    called_tools: list[str] = []

    if client is None and use_llm:
        client, _ = _create_provider_client(active_provider)

    if client is not None:
        handoff_prompt = (
            f"Customer household need: {cleaned_need}\n"
            f"Previous summary: {existing_card.need_summary}\n"
            f"Customer status: {reason_note}\n"
            "Call BOTH `build_provider_brief` and `quote_checklist` for a professional visit. "
            "Include in `already_tried` that the customer "
            f"{'declined the self-check (not comfortable doing it)' if declined_self_check else 'tried the self-check and it did not fix the issue'}. "
            "Do NOT include prices, discounts, or booking claims."
        )
        try:
            tool_calls, _ = _dispatch_provider_call(
                provider=active_provider,
                client=client,
                model=chosen_model,
                system_prompt=SYSTEM_PROMPT,
                conversation=[{"role": "user", "content": handoff_prompt}],
                tools_subset=handoff_tools,
            )
            called_tools = [n for n, _ in tool_calls if n in ("build_provider_brief", "quote_checklist")]
            tool_map = {n: p for n, p in tool_calls}
            if "build_provider_brief" in tool_map:
                b = tool_map["build_provider_brief"]
                brief_text = format_provider_brief(
                    what_is_wrong=str(b.get("what_is_wrong", cleaned_need)),
                    since_when=_sanitize_since_when(
                        str(b.get("since_when", "")),
                        cleaned_need,
                    ),
                    already_tried=_sanitize_already_tried(
                        str(b.get("already_tried", reason_note)),
                        cleaned_need,
                        is_handoff=True,
                    ),
                    what_to_check=NEUTRAL_PROVIDER_REQUEST,
                )
            if "quote_checklist" in tool_map:
                checklist_obj = QuoteChecklist.model_validate(tool_map["quote_checklist"])
        except Exception as exc:
            logger.warning(
                "Handoff tool call fell back to deterministic template (provider=%s, reason=%s)",
                active_provider,
                _sanitize_exception_reason(exc),
            )

    if not brief_text:
        brief_text = format_provider_brief(
            what_is_wrong=existing_card.need_summary,
            since_when="Not stated",
            already_tried=reason_note,
            what_to_check=NEUTRAL_PROVIDER_REQUEST,
        )
    elif reason_note.lower() not in brief_text.lower():
        brief_text = f"{brief_text}\nNote: {reason_note}"

    if checklist_obj is None:
        checklist_obj = QuoteChecklist()

    updated_card = NeedCard(
        need_summary=existing_card.need_summary,
        category=existing_card.category,
        urgency=target_urgency,
        verdict=target_verdict,
        first_checks=[],  # Never show DIY steps on the professional path
        provider_brief=brief_text,
        quote_checklist=checklist_obj,
        questions_to_ask=_sanitize_questions_to_ask(
            existing_card.questions_to_ask,
            target_verdict,
        ),
        safety_note=safety_note,
        confidence=existing_card.confidence,
        follow_up_question=None,
        follow_up_options=[],
        suggest_log_service=existing_card.suggest_log_service,
        suggest_export_calendar=existing_card.suggest_export_calendar,
        calendar_interval_days=existing_card.calendar_interval_days,
        calendar_title=existing_card.calendar_title,
        declined_self_check=declined_self_check,
        self_check_failed=self_check_failed,
    )

    guardrail_errors = validate_guardrails(cleaned_need, updated_card, None)
    if guardrail_errors:
        # Enforce clean deterministic fallback brief/checklist if model text triggered policy guardrail
        updated_card.provider_brief = format_provider_brief(
            what_is_wrong=existing_card.need_summary,
            since_when="Not stated",
            already_tried=reason_note,
            what_to_check=NEUTRAL_PROVIDER_REQUEST,
        )
        updated_card.quote_checklist = QuoteChecklist()
        validate_guardrails(cleaned_need, updated_card, None)

    return AgentResult(
        card=updated_card,
        called_tools=called_tools,
        prompt_version=PROMPT_VERSION,
        provider=active_provider,
    )

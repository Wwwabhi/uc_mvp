"""Multi-provider LLM client (Gemini, Groq, Anthropic) with tool calling, 1-retry, and guardrails."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from pydantic import ValidationError

from src.guardrails import (
    detect_urgent_hazard,
    normalize_ascii_punctuation,
    validate_guardrails,
)
from src.prompts.v1_1 import PROMPT_VERSION, SYSTEM_PROMPT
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

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-120b",
    "anthropic": "claude-sonnet-4-5",
}
SUPPORTED_PROVIDERS = ("gemini", "groq", "anthropic")

MAX_INPUT_CHARS = 1000
MAX_OUTPUT_TOKENS = 1024
REQUEST_TIMEOUT_SECONDS = 20.0

logger = logging.getLogger("need_card.llm")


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
    """Resolve model name for the active provider."""
    if explicit_model:
        return explicit_model
    env_keys = {
        "gemini": "GEMINI_MODEL",
        "groq": "GROQ_MODEL",
        "anthropic": "ANTHROPIC_MODEL",
    }
    configured = get_secret(env_keys.get(provider, "")) or get_secret("LLM_MODEL")
    return configured or DEFAULT_MODELS.get(provider, DEFAULT_MODELS["gemini"])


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


def _tools_for_openai() -> list[dict[str, Any]]:
    """Convert internal tool specs to OpenAI/Groq function-calling format."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            },
        }
        for tool in TOOLS
    ]


def _tools_for_gemini() -> list[Any]:
    """Convert internal tool specs to google-genai Tool(FunctionDeclaration) format."""
    from google.genai import types

    declarations = [
        types.FunctionDeclaration(
            name=tool["name"],
            description=tool["description"],
            parameters_json_schema=tool["input_schema"],
        )
        for tool in TOOLS
    ]
    return [types.Tool(function_declarations=declarations)]


def _call_anthropic(
    *,
    client: Any,
    model: str,
    system_prompt: str,
    conversation: list[dict[str, str]],
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    response = client.messages.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        temperature=0.2,
        system=system_prompt,
        tools=TOOLS,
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
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    messages = [{"role": "system", "content": system_prompt}, *conversation]
    response = client.chat.completions.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        temperature=0.2,
        tools=_tools_for_openai(),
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
        tools=_tools_for_gemini(),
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


def _create_provider_client(provider: str) -> tuple[Optional[Any], Optional[str]]:
    """Instantiate SDK client for the active provider or return a config error message."""
    if provider == "gemini":
        api_key = get_secret("GEMINI_API_KEY")
        if not api_key:
            return None, "Missing GEMINI_API_KEY in secrets/environment."
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(REQUEST_TIMEOUT_SECONDS * 1000)),
        )
        return client, None

    if provider == "groq":
        api_key = get_secret("GROQ_API_KEY")
        if not api_key:
            return None, "Missing GROQ_API_KEY in secrets/environment."
        from groq import Groq

        return Groq(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS), None

    if provider == "anthropic":
        api_key = get_secret("ANTHROPIC_API_KEY")
        if not api_key:
            return None, "Missing ANTHROPIC_API_KEY in secrets/environment."
        from anthropic import Anthropic

        return Anthropic(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS), None

    return None, f"Unsupported LLM_PROVIDER '{provider}'."


def _clean_payload_strings(payload: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not payload:
        return None
    cleaned: dict[str, Any] = {}
    for k, v in payload.items():
        cleaned[k] = normalize_ascii_punctuation(v) if isinstance(v, str) else v
    return cleaned


def _parse_tool_calls(
    tool_calls: list[tuple[str, dict[str, Any]]],
    plain_text: str,
    allow_follow_up: bool,
    provider: str,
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
) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    if provider == "gemini":
        return _call_gemini(
            client=client, model=model, system_prompt=system_prompt, conversation=conversation
        )
    if provider == "groq":
        return _call_groq(
            client=client, model=model, system_prompt=system_prompt, conversation=conversation
        )
    if provider == "anthropic":
        return _call_anthropic(
            client=client, model=model, system_prompt=system_prompt, conversation=conversation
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
        # Automatic secondary free-provider failover (only when caller did not inject a custom client/provider)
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

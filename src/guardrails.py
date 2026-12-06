"""Deterministic post-generation guardrails for Need Card outputs."""

from __future__ import annotations

import re
from typing import Iterable, Optional

from src.schemas import NeedCard, Verdict

# High-risk hazard keywords that MUST escalate to urgent_professional with zero DIY steps.
URGENT_HAZARD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bgas\s+(smell|leak|odou?r|hiss)\b", re.IGNORECASE),
    re.compile(r"\bsmell(s|ing)?\s+gas\b", re.IGNORECASE),
    re.compile(r"\bspark(ing|s|ed)?\b", re.IGNORECASE),
    re.compile(r"\bburning\s+smell\b", re.IGNORECASE),
    re.compile(r"\bsmoke\s+(from|coming)\b", re.IGNORECASE),
    re.compile(r"\b(?:exposed|bare)\s+(?:live\s+)?(?:wir(?:e|es|ing)|copper|conductor)\b", re.IGNORECASE),
    re.compile(r"\b(?:copper|conductor|wire)\b.{0,30}\bexposed\b", re.IGNORECASE),
    re.compile(r"\b(?:live\s+wire|still\s+be\s+live)\b", re.IGNORECASE),
    re.compile(r"\bshock(?:ed|ing)?\b", re.IGNORECASE),
    re.compile(r"\b(?:water|leak|wet|drip|pool(?:ed|ing)?)\b.{0,50}\b(?:socket|switch|wiring|light|bulb|breaker|fuse|panel|extension\s+board|power\s+strip)\b", re.IGNORECASE),
    re.compile(r"\b(?:socket|switch|wiring|light|ceiling\s+light|extension\s+board|power\s+strip)\b.{0,50}\b(?:water|leak|wet|drip|pool(?:ed|ing)?)\b", re.IGNORECASE),
    re.compile(r"\bstructural\s+crack\b", re.IGNORECASE),
    re.compile(r"\bcrack\b.{0,45}\b(?:getting\s+wider|widening|load[- ]bearing)\b", re.IGNORECASE),
)

# Forbidden price, discount, policy, and booking-claim phrases.
FORBIDDEN_OUTPUT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("price_symbol", re.compile(r"(?:₹|\$|€|£)\s*\d+")),
    ("price_currency", re.compile(r"\b(?:rs\.?|inr|usd)\s*\d+\b", re.IGNORECASE)),
    ("discount_term", re.compile(r"\b(?:discount|coupon|promo\s*code|voucher|cashback|membership|\d+%\s*off)\b", re.IGNORECASE)),
    ("policy_claim", re.compile(r"\b(?:urban\s*company\s*(?:policy|guarantees|covers|charges|rating|warranty))\b", re.IGNORECASE)),
    ("booking_claim", re.compile(r"\b(?:i\s+have\s+booked|booking\s+confirmed|i\s+will\s+book|reserved\s+a\s+slot|messaged\s+the\s+provider)\b", re.IGNORECASE)),
)

SMART_CHAR_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
    }
)


def normalize_ascii_punctuation(text: str) -> str:
    """Replace curly apostrophes/quotes/dashes with plain ASCII characters."""
    return text.translate(SMART_CHAR_MAP)


def normalize_card_punctuation(card: NeedCard) -> NeedCard:
    """Normalize punctuation across all user-facing strings in a NeedCard."""
    card.need_summary = normalize_ascii_punctuation(card.need_summary)
    card.first_checks = [normalize_ascii_punctuation(s) for s in card.first_checks]
    card.questions_to_ask = [normalize_ascii_punctuation(s) for s in card.questions_to_ask]
    if card.provider_brief:
        card.provider_brief = normalize_ascii_punctuation(card.provider_brief)
    if card.safety_note:
        card.safety_note = normalize_ascii_punctuation(card.safety_note)
    if card.follow_up_question:
        card.follow_up_question = normalize_ascii_punctuation(card.follow_up_question)
    if card.calendar_title:
        card.calendar_title = normalize_ascii_punctuation(card.calendar_title)
    card.confidence.what_would_change = normalize_ascii_punctuation(
        card.confidence.what_would_change
    )
    if card.quote_checklist:
        for field_name in (
            "visit_charge",
            "labour",
            "parts",
            "warranty",
            "time_estimate",
            "scope_change_rule",
        ):
            val = getattr(card.quote_checklist, field_name)
            setattr(card.quote_checklist, field_name, normalize_ascii_punctuation(val))
    return card


def detect_urgent_hazard(user_text: str) -> bool:
    """Return True if the user's description contains a clear urgent safety hazard."""
    return any(pattern.search(user_text) for pattern in URGENT_HAZARD_PATTERNS)


def _iter_card_strings(card: NeedCard) -> Iterable[str]:
    yield card.need_summary
    yield from card.first_checks
    yield from card.questions_to_ask
    yield card.confidence.what_would_change
    if card.provider_brief:
        yield card.provider_brief
    if card.safety_note:
        yield card.safety_note
    if card.follow_up_question:
        yield card.follow_up_question
    if card.quote_checklist:
        for field_name in (
            "visit_charge",
            "labour",
            "parts",
            "warranty",
            "time_estimate",
            "scope_change_rule",
        ):
            yield getattr(card.quote_checklist, field_name)


def find_policy_violations(texts: Iterable[str]) -> list[str]:
    """Return rule identifiers for any forbidden price, discount, policy, or booking text."""
    violations: list[str] = []
    for text in texts:
        for rule_name, pattern in FORBIDDEN_OUTPUT_PATTERNS:
            if pattern.search(text):
                violations.append(rule_name)
    return sorted(set(violations))


def validate_guardrails(
    user_text: str,
    card: Optional[NeedCard],
    plain_text: Optional[str],
    extra_texts: Optional[Iterable[str]] = None,
) -> list[str]:
    """Validate safety and policy compliance. Returns a list of violation descriptions."""
    errors: list[str] = []
    texts_to_scan: list[str] = []

    if plain_text:
        texts_to_scan.append(plain_text)

    if extra_texts:
        texts_to_scan.extend(str(t) for t in extra_texts if t)

    if card is None and detect_urgent_hazard(user_text):
        errors.append(
            "Safety hazard detected in input: must call triage_need with verdict='urgent_professional' "
            "and zero DIY steps."
        )

    if card is not None:
        normalize_card_punctuation(card)
        texts_to_scan.extend(_iter_card_strings(card))

        if detect_urgent_hazard(user_text):
            if card.verdict != Verdict.URGENT_PROFESSIONAL:
                errors.append(
                    "Safety hazard detected in input: verdict MUST be 'urgent_professional' with no DIY steps."
                )
            if card.first_checks:
                errors.append(
                    "Safety hazard detected: first_checks MUST be empty ([]) for urgent_professional."
                )

    for rule_name in find_policy_violations(texts_to_scan):
        errors.append(
            f"Forbidden content rule triggered ({rule_name}): never mention prices, discounts, "
            "coupons, company policies, or claim to book/contact anyone."
        )

    return errors

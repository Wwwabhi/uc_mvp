"""Deterministic post-generation guardrails for Need Card outputs."""

from __future__ import annotations

import re
from typing import Iterable, Optional

from src.schemas import NeedCard, Verdict

# Liquid and live-electrical building blocks for accurate proximity hazard detection
# Require leak/drip/seep/pool/wet/damp (never bare "water" alone) to prevent appliance false positives.
_LIQUID_CUE = (
    r"(?:leak(?:ing|s|age)?|drip(?:ping|s)?|seep(?:ing|s|age)?|"
    r"pool(?:ed|ing)?|splash(?:ing|ed)?|flood(?:ed|ing)?|wet|damp)"
)
_PROXIMITY_CUE = (
    r"(?:near|around|onto|into|inside|over|under(?:neath)?|through|behind|"
    r"above|next\s+to|close\s+to|reaching|touching|along)"
)
_ELECTRICAL_TARGET = (
    r"(?:wall\s+switch(?:board)?|switch\s*board|light\s+switch|main\s+switch|"
    r"electric(?:al)?\s+switch|power\s+socket|wall\s+socket|socket|power\s+outlet|"
    r"electrical\s+outlet|plug\s+point|wiring|(?:ceiling|wall|tube|pendant|room|"
    r"bathroom|kitchen|bedroom|hall(?:way)?)\s+light|light\s+(?:fixture|fitting|bulb|point|holder)|"
    r"bulb|breaker|mcb|fuse|panel|db\s+box|extension\s+(?:board|cord)|power\s+strip)"
)

# High-risk hazard keywords that MUST escalate to urgent_professional with zero DIY steps.
URGENT_HAZARD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bgas\s+(smell|leak|odou?r|hiss)\b", re.IGNORECASE),
    re.compile(r"\bsmell(s|ing)?\s+gas\b", re.IGNORECASE),
    re.compile(r"\bspark(ing|s|ed)?\b", re.IGNORECASE),
    re.compile(r"\bburning\s+(?:plastic\s+)?smell\b", re.IGNORECASE),
    re.compile(r"\bsmoke\s+(from|coming)\b", re.IGNORECASE),
    re.compile(r"\b(?:exposed|bare)\s+(?:live\s+)?(?:wir(?:e|es|ing)|copper|conductor)\b", re.IGNORECASE),
    re.compile(r"\b(?:copper|conductor|wire)\b.{0,30}\bexposed\b", re.IGNORECASE),
    re.compile(r"\b(?:live\s+wire|still\s+be\s+live)\b", re.IGNORECASE),
    re.compile(r"\b(?:electric(?:al)?\s+shock|(?:got|getting|gave|felt|received)\s+(?:me\s+|us\s+)?(?:a\s+|an\s+)?(?:mild\s+|electric(?:al)?\s+)?shock|shocked\s+by)\b", re.IGNORECASE),
    re.compile(rf"\b{_LIQUID_CUE}\b[^.!?\n]*\b{_PROXIMITY_CUE}\b[^.!?\n]{{0,40}}\b{_ELECTRICAL_TARGET}\b", re.IGNORECASE),
    re.compile(r"\b(?:leak(?:ing|s)?|drip(?:ping|s)?|seep(?:ing|s)?|pool(?:ed|ing)?|splash(?:ing|ed)?)\b[^.!?\n]*\b(?:onto|into|inside|near|around|over)\s+(?:the\s+|a\s+|my\s+)?(?:\w+\s+)?switch\b", re.IGNORECASE),
    re.compile(rf"\b(?:wet|damp|soaked)\s+(?:switch(?:board)?|socket|outlet|wiring|panel|extension\s+(?:board|cord)|power\s+strip)\b", re.IGNORECASE),
    re.compile(rf"\b{_ELECTRICAL_TARGET}\b[^.!?\n]*\b{_LIQUID_CUE}\b", re.IGNORECASE),
    re.compile(r"\bstructural\s+crack\b", re.IGNORECASE),
    re.compile(r"\bcrack\b.{0,45}\b(?:getting\s+wider|widening|load[- ]bearing)\b", re.IGNORECASE),
)

# Forbidden price, discount, policy, and booking-claim phrases.
FORBIDDEN_OUTPUT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("price_symbol", re.compile(r"(?:₹|\$|€|£)\s*\d+")),
    ("price_currency", re.compile(r"\b(?:rs\.?|inr|usd|rupees|dollars)\s*\d+\b", re.IGNORECASE)),
    ("price_amount_word", re.compile(r"\b\d+\s*(?:rupees|dollars|inr|rs\.?)\b", re.IGNORECASE)),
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
    for opt in card.follow_up_options:
        opt.label = normalize_ascii_punctuation(opt.label)
        if opt.hint:
            opt.hint = normalize_ascii_punctuation(opt.hint)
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

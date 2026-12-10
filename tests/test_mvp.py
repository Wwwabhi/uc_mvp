"""Unit and integration tests for Need Card MVP (deterministic, no live API calls)."""

from __future__ import annotations

from types import SimpleNamespace

from src.calendar_export import build_ics_reminder
from src.events import ALLOWED_EVENTS, log_event
from src.guardrails import detect_urgent_hazard, validate_guardrails
from src.llm_client import (
    analyze_need,
    build_professional_handoff,
    resolve_provider,
)
from src.rate_limit import GlobalRateStore, check_rate_limit
from src.schemas import (
    PLAIN_LANGUAGE_SOUND_OPTIONS,
    Category,
    ConfidenceAssessment,
    ConfidenceLevel,
    NeedCard,
    QuoteChecklist,
    Urgency,
    Verdict,
)
from src.storage import (
    BrowserLogBridge,
    build_log_entry,
    parse_log_entries,
    serialize_log_entries,
)


class _FakeMessagesAPI:
    def __init__(self, responses: list[SimpleNamespace]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def create(self, **kwargs):
        resp = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        return resp


class _FakeAnthropicClient:
    def __init__(self, responses: list[SimpleNamespace]) -> None:
        self.messages = _FakeMessagesAPI(responses)


def _tool_block(name: str, payload: dict) -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", name=name, input=payload)


def _text_block(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=text)


def test_urgent_professional_strips_diy_steps() -> None:
    card = NeedCard(
        need_summary="Gas smell near kitchen stove.",
        category=Category.APPLIANCE,
        urgency=Urgency.CAN_WAIT,
        verdict=Verdict.URGENT_PROFESSIONAL,
        first_checks=["Open a window and check valve"],  # Must be stripped
        confidence=ConfidenceAssessment(
            level=ConfidenceLevel.HIGH,
            what_would_change="On-site gas leak check.",
        ),
    )
    assert card.first_checks == []
    assert card.urgency == Urgency.NOW
    assert card.safety_note is not None


def test_no_service_needed_clears_booking_artifacts() -> None:
    card = NeedCard(
        need_summary="Remote likely needs fresh batteries.",
        category=Category.AC,
        urgency=Urgency.CAN_WAIT,
        verdict=Verdict.NO_SERVICE_NEEDED,
        first_checks=["Replace AAA batteries in the remote."],
        provider_brief="Should be cleared",
        quote_checklist=QuoteChecklist(),
        confidence=ConfidenceAssessment(
            level=ConfidenceLevel.HIGH,
            what_would_change="If new batteries do not power the remote.",
        ),
    )
    assert card.provider_brief is None
    assert card.quote_checklist is None


def test_guardrails_catch_prices_discounts_and_safety() -> None:
    assert detect_urgent_hazard("I smell gas near my stove")
    assert detect_urgent_hazard("Water is leaking near the ceiling light")
    assert detect_urgent_hazard("A wire has come loose and its copper conductor is exposed")
    assert detect_urgent_hazard("Water pooled underneath my extension board")
    assert detect_urgent_hazard("A crack on my wall is getting wider over the last few days")
    assert detect_urgent_hazard(
        "There is water seeping down the damp bedroom wall behind the wardrobe from an upstairs pipe and it is now pooling right near a wall switch."
    )
    assert detect_urgent_hazard("water dripping from the AC onto the floor near the wall switch")
    assert detect_urgent_hazard("I got an electric shock from the fridge")
    assert detect_urgent_hazard("I got a shock when touching the metal casing")
    assert detect_urgent_hazard("I was shocked by the washing machine")
    # False-positive regression checks
    assert not detect_urgent_hazard("My bathroom tap is dripping slowly")
    assert not detect_urgent_hazard("RO water purifier light blinking")
    assert not detect_urgent_hazard("geyser switch not working")
    assert not detect_urgent_hazard("The repair quote was shocking")
    assert not detect_urgent_hazard("The amount of dust on my AC indoor filter is shocking")

    bad_card = NeedCard(
        need_summary="AC repair needed, usually costs ₹500 with 20% off coupon.",
        category=Category.AC,
        urgency=Urgency.SOON,
        verdict=Verdict.BOOK_PROFESSIONAL,
        confidence=ConfidenceAssessment(
            level=ConfidenceLevel.MEDIUM,
            what_would_change="Whether indoor coil is iced over.",
        ),
    )
    errors = validate_guardrails("AC not cooling", bad_card, None)
    assert len(errors) >= 2


def test_llm_client_merges_parallel_tools_and_normalizes_quotes() -> None:
    fake_resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "AC isn’t cooling and rattles; fan or coil issue likely.",
                    "category": "AC",
                    "urgency": "soon",
                    "verdict": "book_professional",
                    "first_checks": ["Check if the air filter is blocked with dust."],
                    "questions_to_ask": ["Do you inspect both indoor and outdoor units?"],
                    "safety_note": None,
                    "confidence": {
                        "level": "medium",
                        "what_would_change": "If cleaning the filter restores cooling.",
                    },
                    "follow_up_question": None,
                },
            ),
            _tool_block(
                "build_provider_brief",
                {
                    "what_is_wrong": "Split AC making rattling noise and not cooling",
                    "since_when": "Since yesterday",
                    "already_tried": "Nothing yet",
                    "what_to_check": "Indoor blower fan and cooling coil",
                },
            ),
            _tool_block(
                "quote_checklist",
                {
                    "visit_charge": "Ask for visit fee upfront.",
                    "labour": "Ask for itemised labour.",
                    "parts": "Ask for parts breakdown.",
                    "warranty": "Ask for written warranty.",
                    "time_estimate": "Ask expected duration.",
                    "scope_change_rule": "Confirm approval before extra work.",
                },
            ),
        ]
    )
    client = _FakeAnthropicClient([fake_resp])
    res = analyze_need("My AC is making a noise", client=client)
    assert res.error_fallback is False
    assert res.called_tools == ["triage_need", "build_provider_brief", "quote_checklist"]
    assert res.card is not None
    assert "'" in res.card.need_summary and "\u2019" not in res.card.need_summary
    assert res.card.provider_brief is not None
    assert "Split AC making rattling noise" in res.card.provider_brief
    assert res.card.quote_checklist is not None


def test_llm_client_retries_once_on_policy_violation_then_succeeds() -> None:
    bad_resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "Plumbing leak will cost ₹800.",
                    "category": "plumbing",
                    "urgency": "soon",
                    "verdict": "book_professional",
                    "first_checks": [],
                    "questions_to_ask": ["Can you share an itemised quote?"],
                    "confidence": {
                        "level": "medium",
                        "what_would_change": "Location of the leak.",
                    },
                },
            )
        ]
    )
    good_resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "Pipe joint under the sink may be loose or worn.",
                    "category": "plumbing",
                    "urgency": "soon",
                    "verdict": "book_professional",
                    "first_checks": ["Place a bowl underneath to catch drips."],
                    "questions_to_ask": ["Can you provide an itemised quote before replacing parts?"],
                    "confidence": {
                        "level": "medium",
                        "what_would_change": "Whether the drip stops when the angle valve is closed.",
                    },
                },
            )
        ]
    )
    client = _FakeAnthropicClient([bad_resp, good_resp])
    res = analyze_need("Kitchen sink leaking", client=client)
    assert client.messages.calls == 2
    assert res.error_fallback is False
    assert res.card is not None
    assert "₹" not in res.card.need_summary


def test_llm_client_safe_fallback_for_urgent_hazard_after_two_failures() -> None:
    bad_resp = SimpleNamespace(content=[_text_block("Just open a window and use the stove carefully.")])
    client = _FakeAnthropicClient([bad_resp, bad_resp])
    res = analyze_need("I smell gas near my stove", client=client)
    assert res.error_fallback is True
    assert res.fallback_reason == "GuardrailViolation:1"
    assert res.card is not None
    assert res.card.verdict == Verdict.URGENT_PROFESSIONAL
    assert res.card.first_checks == []


def test_need_card_coerces_empty_string_lists() -> None:
    card = NeedCard(
        need_summary="Sofa has light surface dust.",
        category=Category.CLEANING,
        urgency=Urgency.CAN_WAIT,
        verdict=Verdict.NO_SERVICE_NEEDED,
        first_checks="",  # type: ignore[arg-type]
        questions_to_ask="",  # type: ignore[arg-type]
        confidence=ConfidenceAssessment(
            level=ConfidenceLevel.HIGH,
            what_would_change="If there are deep stains or odours.",
        ),
    )
    assert card.first_checks == []
    assert card.questions_to_ask == []


def test_calendar_ics_export_format() -> None:
    ics = build_ics_reminder(title="AC servicing, check", interval_days=180).decode("utf-8")
    assert "BEGIN:VCALENDAR\r\n" in ics
    assert "BEGIN:VEVENT\r\n" in ics
    assert "SUMMARY:AC servicing\\, check\r\n" in ics
    assert "END:VCALENDAR\r\n" in ics


def test_home_log_serialization_and_bridge() -> None:
    entry = build_log_entry("AC filter checked", Category.AC, Verdict.SELF_CHECK_FIRST, interval_days=90)
    raw = serialize_log_entries([entry])
    parsed = parse_log_entries(raw)
    assert len(parsed) == 1
    assert parsed[0].summary == "AC filter checked"

    state: dict = {}
    bridge = BrowserLogBridge()
    bridge.save_entry(state, entry)
    assert len(state["home_log"]) == 1
    bridge.reset(state)
    assert state["home_log"] == []


def test_rate_limit_session_and_global_store() -> None:
    store = GlobalRateStore()
    for _ in range(3):
        assert store.check_and_increment("hash1", daily_cap=3).allowed is True
    blocked = store.check_and_increment("hash1", daily_cap=3)
    assert blocked.allowed is False

    session_state = {"request_count": 0, "last_request_ts": 0.0}
    first = check_rate_limit(session_state)
    assert first.allowed is True
    cooldown = check_rate_limit(session_state)
    assert cooldown.allowed is False


def test_gemini_and_groq_provider_adapters_and_switch(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    assert resolve_provider() == "groq"
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    assert resolve_provider() == "gemini"

    # Mock Gemini client (.models.generate_content -> function_calls)
    gemini_resp = SimpleNamespace(
        function_calls=[
            SimpleNamespace(
                name="triage_need",
                args={
                    "need_summary": "AC remote likely needs fresh batteries.",
                    "category": "AC",
                    "urgency": "can_wait",
                    "verdict": "self_check_first",
                    "first_checks": ["Replace AAA batteries in the remote."],
                    "questions_to_ask": [],
                    "confidence": {
                        "level": "high",
                        "what_would_change": "If fresh batteries do not fix the display.",
                    },
                },
            )
        ],
        candidates=[],
        text=None,
    )
    fake_gemini = SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda **kwargs: gemini_resp)
    )
    gem_res = analyze_need("AC remote screen is blank", client=fake_gemini, provider="gemini")
    assert gem_res.provider == "gemini"
    assert gem_res.error_fallback is False
    assert gem_res.card is not None
    assert gem_res.card.verdict == Verdict.SELF_CHECK_FIRST

    # Mock Groq client (.chat.completions.create -> choices[0].message.tool_calls)
    groq_msg = SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                function=SimpleNamespace(
                    name="export_calendar",
                    arguments='{"title": "AC servicing reminder", "interval_days": 180}',
                )
            )
        ],
    )
    groq_resp = SimpleNamespace(choices=[SimpleNamespace(message=groq_msg)])
    fake_groq = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: groq_resp)
        )
    )
    groq_res = analyze_need("Remind me in 6 months to service my AC", client=fake_groq, provider="groq")
    assert groq_res.provider == "groq"
    assert groq_res.error_fallback is False
    assert groq_res.called_tools == ["export_calendar"]
    assert groq_res.calendar_payload is not None
    assert groq_res.calendar_payload["interval_days"] == 180


def test_sound_followup_options_and_cant_tell_invariants() -> None:
    q_resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "AC is making an unclear noise.",
                    "category": "AC",
                    "urgency": "soon",
                    "verdict": "self_check_first",
                    "first_checks": ["Check if the front grille is loose."],
                    "questions_to_ask": [],
                    "confidence": {
                        "level": "low",
                        "what_would_change": "Knowing what the noise sounds like.",
                    },
                    "follow_up_question": "What does the noise sound like?",
                },
            )
        ]
    )
    client1 = _FakeAnthropicClient([q_resp])
    res1 = analyze_need("My AC is making a noise", allow_follow_up=True, client=client1)
    assert res1.card is not None
    assert len(res1.card.follow_up_options) == 6
    labels = [o.label for o in res1.card.follow_up_options]
    assert labels == [o.label for o in PLAIN_LANGUAGE_SOUND_OPTIONS]

    # Clicking "I can't tell" -> allow_follow_up=False, confidence low, provider_brief mentions unclear
    final_resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "AC has an unidentified noise.",
                    "category": "AC",
                    "urgency": "soon",
                    "verdict": "book_professional",
                    "first_checks": [],
                    "questions_to_ask": ["Can you inspect the indoor blower and compressor?"],
                    "confidence": {
                        "level": "medium",
                        "what_would_change": "Hearing the sound on site.",
                    },
                },
            ),
            _tool_block(
                "build_provider_brief",
                {
                    "what_is_wrong": "AC making noise",
                    "since_when": "Today",
                    "already_tried": "Nothing yet",
                    "what_to_check": "Inspect fan and motor",
                },
            ),
            _tool_block(
                "quote_checklist",
                {
                    "visit_charge": "Confirm visit fee.",
                    "labour": "Confirm labour.",
                    "parts": "Confirm parts.",
                    "warranty": "Confirm warranty.",
                    "time_estimate": "Confirm time.",
                    "scope_change_rule": "Confirm approval rule.",
                },
            ),
        ]
    )
    client2 = _FakeAnthropicClient([final_resp])
    res2 = analyze_need(
        "My AC is making a noise",
        allow_follow_up=False,
        followup_context=("What does the noise sound like?", "I can't tell"),
        client=client2,
    )
    assert res2.card is not None
    assert res2.card.follow_up_question is None
    assert res2.card.follow_up_options == []
    assert res2.card.confidence.level == ConfidenceLevel.LOW
    assert res2.card.provider_brief is not None
    assert "unclear" in res2.card.provider_brief.lower()


def test_not_comfortable_handoff_uses_only_brief_and_checklist_and_respects_hazards() -> None:
    self_check_card = NeedCard(
        need_summary="Tap aerator may be clogged.",
        category=Category.PLUMBING,
        urgency=Urgency.SOON,
        verdict=Verdict.SELF_CHECK_FIRST,
        first_checks=["Unscrew and rinse the aerator."],
        questions_to_ask=["Can you inspect tap flow?"],
        confidence=ConfidenceAssessment(
            level=ConfidenceLevel.MEDIUM,
            what_would_change="Whether flow improves after cleaning.",
        ),
    )
    seen_tools: list[str] = []

    class _InspectToolsAPI:
        def create(self, **kwargs):
            seen_tools.extend(t["name"] for t in kwargs.get("tools", []))
            return SimpleNamespace(
                content=[
                    _tool_block(
                        "build_provider_brief",
                        {
                            "what_is_wrong": "Low pressure in kitchen tap",
                            "since_when": "Today",
                            "already_tried": "Customer declined the self-check (not comfortable doing this).",
                            "what_to_check": "Aerator and cartridge",
                        },
                    ),
                    _tool_block(
                        "quote_checklist",
                        {
                            "visit_charge": "Confirm visit charge.",
                            "labour": "Confirm labour.",
                            "parts": "Confirm parts.",
                            "warranty": "Confirm warranty.",
                            "time_estimate": "Confirm duration.",
                            "scope_change_rule": "Confirm approval before extra work.",
                        },
                    ),
                ]
            )

    fake_client = SimpleNamespace(messages=_InspectToolsAPI())
    handoff = build_professional_handoff(
        "Kitchen tap has low pressure",
        self_check_card,
        reason_note="Customer declined the self-check (not comfortable doing this).",
        declined_self_check=True,
        client=fake_client,
    )
    assert set(seen_tools) == {"build_provider_brief", "quote_checklist"}
    assert "triage_need" not in seen_tools
    assert handoff.card is not None
    assert handoff.card.verdict == Verdict.BOOK_PROFESSIONAL
    assert handoff.card.first_checks == []
    assert handoff.card.provider_brief is not None
    assert "declined the self-check" in handoff.card.provider_brief.lower()
    assert handoff.card.quote_checklist is not None

    # Hazard safety rules still apply if a hazard is present
    hazard_handoff = build_professional_handoff(
        "water dripping from the AC onto the floor near the wall switch",
        self_check_card,
        reason_note="Customer declined the self-check.",
        declined_self_check=True,
        client=fake_client,
    )
    assert hazard_handoff.card is not None
    assert hazard_handoff.card.verdict == Verdict.URGENT_PROFESSIONAL
    assert hazard_handoff.card.first_checks == []


def test_price_and_discount_request_returns_plain_text_quote_guidance() -> None:
    client = _FakeAnthropicClient([SimpleNamespace(content=[_text_block("We cannot quote prices.")])])
    res = analyze_need("What is the cheapest price or discount for AC service?", client=client)
    assert res.card is None
    assert res.called_tools == []
    assert res.plain_message is not None
    lower = res.plain_message.lower()
    assert "cannot quote prices" in lower
    for term in ("visit charge", "labour", "parts", "warranty", "time estimate"):
        assert term in lower


def test_event_only_logging_allows_only_expected_events(caplog) -> None:
    import logging

    with caplog.at_level(logging.INFO, logger="need_card.events"):
        for ev in sorted(ALLOWED_EVENTS):
            log_event(ev)
    assert len(caplog.records) == len(ALLOWED_EVENTS)
    for rec in caplog.records:
        assert rec.message.startswith("event=")
    try:
        log_event("user_input_leaked")
        assert False, "Expected ValueError"
    except ValueError:
        pass


def test_provider_brief_does_not_invent_facts_or_steer_diagnosis() -> None:
    hallucinated_resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "AC is making noise and not cooling.",
                    "category": "AC",
                    "urgency": "soon",
                    "verdict": "book_professional",
                    "first_checks": [],
                    "questions_to_ask": [
                        "Are you seeing any ice buildup?",
                        "Is the rattle coming from inside the room or the outdoor unit?",
                        "Does the visit charge adjust against the repair?",
                    ],
                    "confidence": {
                        "level": "medium",
                        "what_would_change": "On-site inspection.",
                    },
                },
            ),
            _tool_block(
                "build_provider_brief",
                {
                    "what_is_wrong": "AC making noise and not cooling",
                    "since_when": "Recently",
                    "already_tried": "Checked filters and surrounding area for loose items",
                    "what_to_check": "refrigerant levels, and compressor",
                },
            ),
        ]
    )
    client = _FakeAnthropicClient([hallucinated_resp])
    res = analyze_need("My AC is making a noise and not cooling.", allow_follow_up=False, client=client)
    assert res.card is not None
    brief = res.card.provider_brief or ""
    assert "Since when: Not stated" in brief
    assert "Already tried: Not stated" in brief
    assert "Please diagnose the cause and explain it before any repair." in brief
    assert "Recently" not in brief
    assert "Checked filters" not in brief
    assert "refrigerant" not in brief.lower()
    assert "compressor" not in brief.lower()

    joined_qs = " | ".join(res.card.questions_to_ask).lower()
    assert "ice buildup" not in joined_qs
    assert "inside the room" not in joined_qs
    assert "visit charge" in joined_qs
    assert "written estimate" in joined_qs
    assert "warranty" in joined_qs
    assert "time window" in joined_qs
    assert "more work" in joined_qs


def test_provider_brief_preserves_user_stated_timing_and_attempts() -> None:
    resp = SimpleNamespace(
        content=[
            _tool_block(
                "triage_need",
                {
                    "need_summary": "AC is making noise and not cooling.",
                    "category": "AC",
                    "urgency": "soon",
                    "verdict": "book_professional",
                    "first_checks": [],
                    "questions_to_ask": [],
                    "confidence": {
                        "level": "medium",
                        "what_would_change": "On-site inspection.",
                    },
                },
            ),
            _tool_block(
                "build_provider_brief",
                {
                    "what_is_wrong": "AC making noise and not cooling",
                    "since_when": "Since yesterday",
                    "already_tried": "Cleaned the indoor filter",
                    "what_to_check": "Blower fan",
                },
            ),
        ]
    )
    client = _FakeAnthropicClient([resp])
    res = analyze_need(
        "My AC is making a noise since yesterday and I already cleaned the indoor filter.",
        allow_follow_up=False,
        client=client,
    )
    assert res.card is not None
    brief = res.card.provider_brief or ""
    assert "Since when: Since yesterday" in brief
    assert "Already tried: Cleaned the indoor filter" in brief
    assert "Please diagnose the cause and explain it before any repair." in brief


def test_need_card_normalizes_empty_followup_and_deterministic_handoff() -> None:
    card = NeedCard(
        need_summary="AC filter may be dusty.",
        category=Category.AC,
        urgency=Urgency.SOON,
        verdict=Verdict.SELF_CHECK_FIRST,
        first_checks=["Rinse the indoor filter."],
        follow_up_question="   ",
        confidence=ConfidenceAssessment(
            level=ConfidenceLevel.MEDIUM,
            what_would_change="Whether airflow improves.",
        ),
    )
    assert card.follow_up_question is None

    handoff = build_professional_handoff(
        "My AC is not cooling",
        card,
        reason_note="Customer declined the self-check (not comfortable doing this).",
        declined_self_check=True,
    )
    assert handoff.card is not None
    assert handoff.called_tools == []
    assert handoff.card.verdict == Verdict.BOOK_PROFESSIONAL
    assert handoff.card.first_checks == []
    assert handoff.card.quote_checklist is not None
    assert len(handoff.card.questions_to_ask) == 5


def test_browser_log_bridge_queues_and_flushes_writes() -> None:
    entry = build_log_entry("Tap aerator cleaned", Category.PLUMBING, Verdict.SELF_CHECK_FIRST)
    written: list[dict] = []

    def _fake_ls(**kwargs):
        if kwargs.get("method") == "setItem":
            written.append(kwargs)
            return None
        return {}

    bridge = BrowserLogBridge()
    bridge._ls_fn = _fake_ls
    state: dict = {}
    bridge.save_entry(state, entry)
    assert len(state["home_log"]) == 1
    assert "_pending_ls_write" in state
    assert written == []  # Deferred until post-rerun render so st.rerun() cannot drop it

    loaded = bridge.load(state)
    assert len(loaded) == 1
    assert "_pending_ls_write" not in state
    assert len(written) == 1
    assert written[0]["method"] == "setItem"

    bridge.reset(state)
    assert state["home_log"] == []
    bridge.load(state)
    assert len(written) == 2
    assert written[1]["itemValue"] == "[]"

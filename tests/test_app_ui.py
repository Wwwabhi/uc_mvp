"""Streamlit AppTest verification for app.py rendering, sound buttons, handoff, and feedback."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.llm_client import AgentResult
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

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def _mock_ac_result() -> AgentResult:
    return AgentResult(
        card=NeedCard(
            need_summary="AC may have a dusty filter or blower fan issue.",
            category=Category.AC,
            urgency=Urgency.SOON,
            verdict=Verdict.BOOK_PROFESSIONAL,
            first_checks=["Check if the indoor filter has visible dust."],
            provider_brief=(
                "Issue: AC making noise and not cooling\n"
                "Since when: Today\n"
                "Already tried: Checked filter\n"
                "Please check: Indoor blower and cooling performance"
            ),
            quote_checklist=QuoteChecklist(),
            questions_to_ask=["Does the visit fee adjust into the final bill?"],
            confidence=ConfidenceAssessment(
                level=ConfidenceLevel.MEDIUM,
                what_would_change="Whether airflow improves after cleaning the filter.",
            ),
            suggest_export_calendar=True,
            calendar_interval_days=180,
            calendar_title="AC filter & servicing check",
        ),
        called_tools=["triage_need", "build_provider_brief", "quote_checklist"],
    )


def _mock_sound_followup_result() -> AgentResult:
    return AgentResult(
        card=NeedCard(
            need_summary="AC noise needs clarification.",
            category=Category.AC,
            urgency=Urgency.SOON,
            verdict=Verdict.SELF_CHECK_FIRST,
            first_checks=["Check if the front panel is loose."],
            questions_to_ask=[],
            confidence=ConfidenceAssessment(
                level=ConfidenceLevel.LOW,
                what_would_change="Type of sound.",
            ),
            follow_up_question="What does the noise sound like?",
            follow_up_options=list(PLAIN_LANGUAGE_SOUND_OPTIONS),
        ),
        called_tools=["triage_need"],
    )


def _mock_self_check_result() -> AgentResult:
    return AgentResult(
        card=NeedCard(
            need_summary="Tap aerator may be blocked with mineral scale.",
            category=Category.PLUMBING,
            urgency=Urgency.SOON,
            verdict=Verdict.SELF_CHECK_FIRST,
            first_checks=["Unscrew the tap aerator and rinse the mesh under water."],
            questions_to_ask=["Can you clear or replace the aerator?"],
            confidence=ConfidenceAssessment(
                level=ConfidenceLevel.HIGH,
                what_would_change="Whether water flow returns after rinsing.",
            ),
        ),
        called_tools=["triage_need"],
    )


def test_app_initial_render_shows_chips_and_disclaimer() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception
    assert len(at.button) >= 3
    markdown_text = "\n".join(el.value for el in at.markdown)
    assert "Independent prototype. Not affiliated with Urban Company." in markdown_text


def test_app_example_chip_flow_renders_need_card_and_helpful_buttons() -> None:
    with patch("src.llm_client.analyze_need", return_value=_mock_ac_result()):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        ac_chip = next(b for b in at.button if b.label == "AC noise")
        ac_chip.click().run()
        assert not at.exception
        markdown_text = "\n".join(el.value for el in at.markdown)
        assert "Your question" in markdown_text
        assert "My AC is making a noise and not cooling." in markdown_text
        assert markdown_text.index("Your question") < markdown_text.index("Book a professional")
        assert "Book a professional" in markdown_text
        assert "AC may have a dusty filter" in markdown_text
        button_labels = [b.label for b in at.button]
        assert "Helpful" in button_labels
        assert "Not helpful" in button_labels
        assert "AC noise" not in button_labels

        back_btn = next(b for b in at.button if b.key == "result_back_btn")
        back_btn.click().run()
        assert not at.exception
        # Before voting, clicking back opens the "Was this helpful?" bottom sheet
        assert any(b.key == "sheet_helpful_yes" for b in at.button)
        assert any(b.key == "sheet_helpful_no" for b in at.button)
        sheet_yes = next(b for b in at.button if b.key == "sheet_helpful_yes")
        sheet_yes.click().run()
        assert not at.exception
        assert any(b.label == "AC noise" for b in at.button)


def test_loading_screen_pending_job_renders_morphing_appliances() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    at.session_state["pending_job"] = {
        "kind": "triage",
        "text": "",
        "allow_follow_up": True,
        "followup_context": None,
    }
    at.run()
    assert not at.exception
    # When pending_job triggers _run_triage on empty text, verify clean fallback to home notice
    assert any("Tell us briefly what needs fixing" in el.value for el in at.info)


def test_render_loading_screen_markup_contains_message_and_appliances() -> None:
    from unittest.mock import patch as _patch
    from ui.components import render_loading_screen

    captured: list[str] = []
    with _patch("ui.components.st.markdown", side_effect=lambda html_str, **kw: captured.append(html_str)):
        render_loading_screen()

    assert len(captured) == 1
    body = captured[0]
    assert "We are finding the best possible solution for you" in body
    assert "Checking safety, quick home checks" not in body
    assert "nc-morph-halo" not in body
    assert "nc-loading-dots" not in body
    assert "nc-appliance-1" in body
    assert "nc-appliance-4" in body


def test_app_sound_buttons_and_not_comfortable_handoff() -> None:
    with (
        patch("src.llm_client.analyze_need", side_effect=[_mock_sound_followup_result(), _mock_self_check_result()]),
        patch("src.llm_client.build_professional_handoff", return_value=_mock_ac_result()),
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        ac_chip = next(b for b in at.button if b.label == "AC noise")
        ac_chip.click().run()
        assert not at.exception
        labels = [b.label for b in at.button]
        assert "Rattle (like loose pebbles in a tin)" in labels
        assert "I can't tell" in labels

        cant_tell_btn = next(b for b in at.button if b.label == "I can't tell")
        cant_tell_btn.click().run()
        assert not at.exception
        labels_after = [b.label for b in at.button]
        assert "I'm not comfortable doing this" in labels_after
        assert "Yes" in labels_after
        assert "No" in labels_after

        not_comfort_btn = next(b for b in at.button if b.label == "I'm not comfortable doing this")
        not_comfort_btn.click().run()
        assert not at.exception
        markdown_text = "\n".join(el.value for el in at.markdown)
        assert "Your question" in markdown_text
        assert "My AC is making a noise and not cooling." in markdown_text
        assert markdown_text.index("Your question") < markdown_text.index("Book a professional")
        assert "Book a professional" in markdown_text


def test_home_screen_has_no_fabricated_resolved_counts() -> None:
    from ui.styles import GLOBAL_CSS

    assert "resolved" not in GLOBAL_CSS.lower()
    assert "4.5k" not in GLOBAL_CSS.lower()
    assert "2.3k" not in GLOBAL_CSS.lower()
    assert "1.1k" not in GLOBAL_CSS.lower()


def test_reminder_and_home_log_hidden_until_job_done_or_self_check_fixed() -> None:
    # 1. Book professional: reminder & home log hidden until "Mark job done" is clicked
    with patch("src.llm_client.analyze_need", return_value=_mock_ac_result()):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        ac_chip = next(b for b in at.button if b.label == "AC noise")
        ac_chip.click().run()
        assert not at.exception

        assert not any(b.label == "Save to my home log" for b in at.button)
        assert not any("Next due reminder" in sb.label for sb in at.selectbox)
        mark_done_btn = next(b for b in at.button if b.label == "Mark job done")
        mark_done_btn.click().run()
        assert not at.exception
        assert any(b.label == "Save to my home log" for b in at.button)
        assert any("Next due reminder" in sb.label for sb in at.selectbox)

    # 2. Self check first: reminder & home log hidden until "Did that fix it?" -> Yes
    self_check_with_cal = _mock_self_check_result()
    assert self_check_with_cal.card is not None
    self_check_with_cal.card.suggest_export_calendar = True
    self_check_with_cal.card.calendar_interval_days = 180
    self_check_with_cal.card.calendar_title = "Tap aerator check"

    with patch("src.llm_client.analyze_need", return_value=self_check_with_cal):
        at2 = AppTest.from_file(APP_PATH, default_timeout=15)
        at2.run()
        tap_chip = next(b for b in at2.button if b.label == "Leaking tap")
        tap_chip.click().run()
        assert not at2.exception

        assert not any(b.label == "Save to my home log" for b in at2.button)
        assert not any("Next due reminder" in sb.label for sb in at2.selectbox)
        yes_btn = next(b for b in at2.button if b.label == "Yes")
        yes_btn.click().run()
        assert not at2.exception
        assert any(b.label == "Save to my home log" for b in at2.button)
        assert any("Next due reminder" in sb.label for sb in at2.selectbox)


def test_log_payload_prevents_duplicate_save_and_error_fallback_preserves_quota() -> None:
    log_res = AgentResult(
        card=None,
        called_tools=["log_service"],
        log_payload={"category": "plumbing", "summary": "Cleaned the tap aerator"},
    )
    with patch("src.llm_client.analyze_need", return_value=log_res):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        at.text_area[0].input("Log that I cleaned the tap aerator today")
        submit_btn = next(b for b in at.button if b.icon == ":material/arrow_upward:")
        submit_btn.click().run()
        assert not at.exception

        save_btn = next(b for b in at.button if b.label == "Save this job to my home log")
        save_btn.click().run()
        assert not at.exception
        assert any("Saved to your browser's home log." in el.value for el in at.success)
        assert not any(b.label == "Save this job to my home log" for b in at.button)
        assert len(at.session_state["home_log"]) == 1
        assert at.session_state["home_log"][0].verdict == "self_check_first"

    err_res = AgentResult(
        card=None,
        plain_message="Temporary error",
        error_fallback=True,
        fallback_reason="ServerError:503:UNAVAILABLE",
    )
    with patch("src.llm_client.analyze_need", return_value=err_res):
        at2 = AppTest.from_file(APP_PATH, default_timeout=15)
        at2.run()
        ac_chip = next(b for b in at2.button if b.label == "AC noise")
        ac_chip.click().run()
        assert not at2.exception
        assert at2.session_state["request_count"] == 0
        assert at2.session_state["last_request_ts"] == 0.0

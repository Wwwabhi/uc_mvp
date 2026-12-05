"""Streamlit AppTest verification for app.py rendering and mocked user flow."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.llm_client import AgentResult
from src.schemas import (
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


def test_app_initial_render_shows_chips_and_disclaimer() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception
    assert len(at.button) >= 3  # 3 example chips
    markdown_text = "\n".join(el.value for el in at.markdown)
    assert "Independent prototype. Not affiliated with Urban Company." in markdown_text


def test_app_example_chip_flow_renders_need_card() -> None:
    with patch("src.llm_client.analyze_need", return_value=_mock_ac_result()):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        # Click the first chip ("AC noise")
        at.button[0].click().run()
        assert not at.exception
        markdown_text = "\n".join(el.value for el in at.markdown)
        assert "Book a professional" in markdown_text
        assert "AC may have a dusty filter" in markdown_text

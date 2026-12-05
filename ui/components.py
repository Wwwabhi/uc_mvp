"""Reusable Streamlit UI rendering components for Need Card."""

from __future__ import annotations

import html
import json
from typing import Callable, Optional

import streamlit as st
import streamlit.components.v1 as components

from src.calendar_export import build_ics_reminder
from src.schemas import NeedCard, Verdict
from src.storage import HomeLogEntry, entry_from_card
from ui.styles import URGENCY_LABELS, VERDICT_STYLES

INTERVAL_OPTIONS: dict[str, int] = {
    "1 month (30 days)": 30,
    "3 months (90 days)": 90,
    "6 months (180 days)": 180,
    "1 year (365 days)": 365,
}


def render_copy_button(text_to_copy: str, button_key: str) -> None:
    """Render a large, mobile-friendly HTML/JS clipboard copy button."""
    encoded = json.dumps(text_to_copy)
    safe_id = html.escape(button_key)
    components.html(
        f"""
        <div style="margin: 6px 0 2px 0;">
          <button id="btn_{safe_id}" type="button" style="
            width: 100%;
            min-height: 44px;
            background: #1D4ED8;
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            font-family: system-ui, -apple-system, sans-serif;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
          ">📋 Copy summary for provider</button>
        </div>
        <script>
          const btn = document.getElementById("btn_{safe_id}");
          const payload = {encoded};
          btn.addEventListener("click", async () => {{
            try {{
              await navigator.clipboard.writeText(payload);
              btn.textContent = "✓ Copied to clipboard!";
              btn.style.background = "#059669";
              setTimeout(() => {{
                btn.textContent = "📋 Copy summary for provider";
                btn.style.background = "#1D4ED8";
              }}, 2200);
            }} catch (err) {{
              btn.textContent = "Select text below to copy";
              btn.style.background = "#475569";
            }}
          }});
        </script>
        """,
        height=56,
    )


def _should_show_calendar(card: NeedCard) -> bool:
    if card.suggest_export_calendar:
        return True
    return card.verdict != Verdict.URGENT_PROFESSIONAL and card.calendar_interval_days is not None


def render_need_card(
    card: NeedCard,
    *,
    card_id: str,
    already_saved: bool,
    on_save_log: Callable[[HomeLogEntry], None],
) -> None:
    """Render a full Need Card with conditional sections and client-side actions."""
    badge = VERDICT_STYLES[card.verdict]
    urgency_text = URGENCY_LABELS[card.urgency]
    category_label = html.escape(card.category.value.title() if card.category.value != "AC" else "AC")

    safety_html = ""
    if card.safety_note:
        safety_html = (
            f'<div class="nc-safety"><strong>Safety note:</strong> '
            f"{html.escape(card.safety_note)}</div>"
        )

    st.markdown(
        f"""
        <div class="nc-card">
          <div class="nc-badge" style="background:{badge.bg}; border:1px solid {badge.border}; color:{badge.text};">
            <span>{badge.icon}</span>
            <span>{html.escape(badge.label)}</span>
          </div>
          <div class="nc-meta-row">
            <span class="nc-chip">Category: {category_label}</span>
            <span class="nc-chip">{html.escape(urgency_text)}</span>
          </div>
          <p class="nc-summary">{html.escape(card.need_summary)}</p>
          {safety_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if card.first_checks and card.verdict != Verdict.URGENT_PROFESSIONAL:
        st.markdown('<div class="nc-section-title">What to check first</div>', unsafe_allow_html=True)
        for idx, step in enumerate(card.first_checks, start=1):
            st.markdown(f"**{idx}.** {step}")

    if card.provider_brief:
        st.markdown('<div class="nc-section-title">Provider brief (paste-ready)</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="nc-brief-box">{html.escape(card.provider_brief)}</div>',
            unsafe_allow_html=True,
        )
        render_copy_button(card.provider_brief, button_key=card_id)
        with st.expander("Or copy manually", expanded=False):
            st.code(card.provider_brief, language=None)

    if card.quote_checklist:
        with st.expander("What a clear quote should include", expanded=True):
            qc = card.quote_checklist
            st.markdown(
                "\n".join(
                    [
                        f"- **Visit charge:** {qc.visit_charge}",
                        f"- **Labour:** {qc.labour}",
                        f"- **Parts:** {qc.parts}",
                        f"- **Warranty:** {qc.warranty}",
                        f"- **Time estimate:** {qc.time_estimate}",
                        f"- **If more work is found:** {qc.scope_change_rule}",
                    ]
                )
            )

    if card.questions_to_ask:
        st.markdown('<div class="nc-section-title">Questions to ask any provider</div>', unsafe_allow_html=True)
        for question in card.questions_to_ask:
            st.markdown(f"- {question}")

    st.markdown(
        f"""
        <div class="nc-confidence">
          <strong>Confidence: {html.escape(card.confidence.level.value.title())}</strong> —
          {html.escape(card.confidence.what_would_change)}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Conditional action buttons: shown only when relevant
    show_log_btn = card.verdict != Verdict.NO_SERVICE_NEEDED or card.suggest_log_service
    show_cal_btn = _should_show_calendar(card)

    if show_log_btn or show_cal_btn:
        st.markdown('<div class="nc-section-title">Save or set a reminder (stays on your device)</div>', unsafe_allow_html=True)

        chosen_days: Optional[int] = card.calendar_interval_days
        if show_cal_btn:
            default_days = card.calendar_interval_days or 180
            default_label = min(
                INTERVAL_OPTIONS.keys(),
                key=lambda lbl: abs(INTERVAL_OPTIONS[lbl] - default_days),
            )
            chosen_label = st.selectbox(
                "Next due reminder interval",
                options=list(INTERVAL_OPTIONS.keys()),
                index=list(INTERVAL_OPTIONS.keys()).index(default_label),
                key=f"cal_interval_{card_id}",
            )
            chosen_days = INTERVAL_OPTIONS[chosen_label]

        col1, col2 = st.columns(2)
        if show_log_btn:
            with col1:
                if already_saved:
                    st.success("✓ Saved to home log")
                elif st.button("Save to my home log", key=f"save_log_{card_id}", use_container_width=True):
                    entry = entry_from_card(card, interval_days=chosen_days)
                    on_save_log(entry)
                    st.rerun()

        if show_cal_btn and chosen_days:
            with col2:
                title = card.calendar_title or f"{card.category.value} check-in"
                ics_bytes = build_ics_reminder(
                    title=title,
                    interval_days=chosen_days,
                    description=card.need_summary,
                )
                st.download_button(
                    label="Add to calendar (.ics)",
                    data=ics_bytes,
                    file_name="need-card-reminder.ics",
                    mime="text/calendar",
                    key=f"dl_ics_{card_id}",
                    use_container_width=True,
                )


def render_home_log(entries: list[HomeLogEntry], on_reset: Callable[[], None]) -> None:
    """Render the browser-local home job log with a reset button."""
    if not entries:
        return
    with st.expander(f"My home log ({len(entries)})", expanded=False):
        st.caption("Saved only in this browser. Nothing is stored on our server.")
        for entry in entries:
            due_part = f" · Next due: {entry.next_due_date}" if entry.next_due_date else ""
            st.markdown(
                f"- **{entry.saved_at}** · `{entry.category}` — {entry.summary}{due_part}"
            )
        if st.button("Reset home log", key="reset_home_log_btn"):
            on_reset()
            st.rerun()


def render_footer() -> None:
    """Render the mandatory disclaimer footer."""
    st.markdown(
        """
        <div class="nc-footer">
          Independent prototype. Not affiliated with Urban Company.
          Not a substitute for a licensed professional.
        </div>
        """,
        unsafe_allow_html=True,
    )

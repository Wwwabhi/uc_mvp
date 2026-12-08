"""Reusable Streamlit UI rendering components for Need Card."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Callable, Optional

import streamlit as st
import streamlit.components.v1 as components

from src.calendar_export import build_ics_reminder
from src.events import log_event
from src.schemas import NeedCard, Verdict
from src.storage import HomeLogEntry, entry_from_card
from ui.styles import URGENCY_LABELS, VERDICT_STYLES

INTERVAL_OPTIONS: dict[str, int] = {
    "1 month (30 days)": 30,
    "3 months (90 days)": 90,
    "6 months (180 days)": 180,
    "1 year (365 days)": 365,
}

_COPY_COMPONENT_DIR = Path(__file__).resolve().parent / "copy_button"
_copy_button_component = components.declare_component(
    "need_card_copy_button",
    path=str(_COPY_COMPONENT_DIR),
)


def render_copy_button(text_to_copy: str, button_key: str) -> None:
    """Render a mobile-friendly clipboard copy button and log summary_copied once per copy."""
    copy_count = _copy_button_component(text=text_to_copy, key=f"copy_cmp_{button_key}", default=0)
    last_seen_key = f"_last_copy_count_{button_key}"
    last_seen = int(st.session_state.get(last_seen_key, 0))
    if isinstance(copy_count, int) and copy_count > last_seen:
        st.session_state[last_seen_key] = copy_count
        log_event("summary_copied")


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
    on_not_comfortable: Optional[Callable[[], None]] = None,
    on_self_check_failed: Optional[Callable[[], None]] = None,
) -> None:
    """Render a full Need Card with conditional sections, check-ins, and client-side actions."""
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
        with st.container():
            st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
            st.markdown('<div class="nc-section-title">What to check first</div>', unsafe_allow_html=True)
            for idx, step in enumerate(card.first_checks, start=1):
                st.markdown(f"**{idx}.** {step}")

            # Item 2: "I'm not comfortable doing this" under checks for self_check_first
            if card.verdict == Verdict.SELF_CHECK_FIRST and on_not_comfortable is not None:
                if st.button(
                    "I'm not comfortable doing this",
                    key=f"not_comfortable_{card_id}",
                    use_container_width=True,
                ):
                    log_event("not_comfortable")
                    on_not_comfortable()
                    st.rerun()

    # Item 3: "Did that fix it?" after a self_check_first card, or "Mark job done" on pro cards
    fixed_state_key = f"self_check_outcome_{card_id}"
    job_done_key = f"job_done_{card_id}"
    job_done = bool(st.session_state.get(job_done_key))

    if card.verdict == Verdict.SELF_CHECK_FIRST:
        with st.container():
            st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
            st.markdown('<div class="nc-section-title">Did that fix it?</div>', unsafe_allow_html=True)
            outcome = st.session_state.get(fixed_state_key)
            if outcome == "fixed":
                st.success("Glad that worked! You can save this to your home log or set a reminder below.")
            else:
                col_yes, col_no = st.columns(2)
                with col_yes:
                    if st.button("Yes", key=f"fixed_yes_{card_id}", use_container_width=True):
                        st.session_state[fixed_state_key] = "fixed"
                        log_event("self_check_fixed")
                        st.rerun()
                with col_no:
                    if st.button("No", key=f"fixed_no_{card_id}", use_container_width=True):
                        log_event("self_check_failed")
                        if on_self_check_failed is not None:
                            on_self_check_failed()
                        st.rerun()
    elif card.verdict in (Verdict.BOOK_PROFESSIONAL, Verdict.URGENT_PROFESSIONAL):
        with st.container():
            st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
            st.markdown('<div class="nc-section-title">After the repair</div>', unsafe_allow_html=True)
            if job_done:
                st.success("Marked as done. You can save this to your home log or set a reminder below.")
            else:
                if st.button("Mark job done", key=f"mark_done_{card_id}", use_container_width=True):
                    st.session_state[job_done_key] = True
                    st.rerun()

    if card.provider_brief:
        with st.container():
            st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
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
        with st.container():
            st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
            st.markdown('<div class="nc-section-title">Questions to ask any provider</div>', unsafe_allow_html=True)
            for question in card.questions_to_ask:
                st.markdown(f"- {question}")

    st.markdown(
        f"""
        <div class="nc-confidence">
          <strong>Confidence: {html.escape(card.confidence.level.value.title())}</strong> -
          {html.escape(card.confidence.what_would_change)}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Conditional action buttons: shown only after self-check fixed it or job is marked done
    fixed_confirmed = st.session_state.get(fixed_state_key) == "fixed"
    is_resolved = fixed_confirmed or job_done or card.suggest_log_service
    show_log_btn = is_resolved
    show_cal_btn = is_resolved and _should_show_calendar(card)

    if show_log_btn or show_cal_btn:
        with st.container():
            st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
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
                        st.success("Saved to home log")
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

    # Item 3: "Was this helpful?" on every card
    helpful_key = f"helpful_vote_{card_id}"
    with st.container():
        st.markdown('<span class="nc-block-card"></span>', unsafe_allow_html=True)
        st.markdown('<div class="nc-section-title">Was this helpful?</div>', unsafe_allow_html=True)
        vote = st.session_state.get(helpful_key)
        if vote is not None:
            st.caption("Thanks for your feedback!")
        else:
            col_h1, col_h2 = st.columns(2)
            with col_h1:
                if st.button("Helpful", key=f"helpful_yes_{card_id}", use_container_width=True):
                    st.session_state[helpful_key] = "yes"
                    log_event("helpful_yes")
                    st.rerun()
            with col_h2:
                if st.button("Not helpful", key=f"helpful_no_{card_id}", use_container_width=True):
                    st.session_state[helpful_key] = "no"
                    log_event("helpful_no")
                    st.rerun()


def render_home_log(entries: list[HomeLogEntry], on_reset: Callable[[], None]) -> None:
    """Render the browser-local home job log with a reset button."""
    if not entries:
        return
    with st.expander(f"My home log ({len(entries)})", expanded=False):
        st.caption("Saved only in this browser. Nothing is stored on our server.")
        for entry in entries:
            due_part = f" · Next due: {entry.next_due_date}" if entry.next_due_date else ""
            st.markdown(
                f"- **{entry.saved_at}** · `{entry.category}` - {entry.summary}{due_part}"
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


def render_loading_screen() -> None:
    """Render a dedicated full-frame loading screen with morphing home appliances."""
    loading_html = "\n".join(
        [
            '<div class="nc-loading-screen" role="status" aria-live="polite">',
            '<div class="nc-morph-stage" aria-hidden="true">',
            '<div class="nc-appliance nc-appliance-1">',
            '<svg viewBox="0 0 96 96" width="84" height="84" fill="none" xmlns="http://www.w3.org/2000/svg">',
            '<rect x="12" y="24" width="72" height="34" rx="10" fill="#F3F2FE" stroke="#630ED4" stroke-width="3"/>',
            '<line x1="22" y1="48" x2="74" y2="48" stroke="#630ED4" stroke-width="2.6" stroke-linecap="round"/>',
            '<circle cx="71" cy="34" r="3" fill="#630ED4"/>',
            '<path d="M30 66 C28 71, 32 74, 30 79" stroke="#7C3AED" stroke-width="2.6" stroke-linecap="round"/>',
            '<path d="M48 66 C46 71, 50 74, 48 79" stroke="#7C3AED" stroke-width="2.6" stroke-linecap="round"/>',
            '<path d="M66 66 C64 71, 68 74, 66 79" stroke="#7C3AED" stroke-width="2.6" stroke-linecap="round"/>',
            "</svg>",
            "</div>",
            '<div class="nc-appliance nc-appliance-2">',
            '<svg viewBox="0 0 96 96" width="84" height="84" fill="none" xmlns="http://www.w3.org/2000/svg">',
            '<rect x="20" y="14" width="56" height="68" rx="12" fill="#F3F2FE" stroke="#630ED4" stroke-width="3"/>',
            '<line x1="20" y1="30" x2="76" y2="30" stroke="#630ED4" stroke-width="2.6"/>',
            '<circle cx="32" cy="22" r="2.8" fill="#630ED4"/>',
            '<circle cx="42" cy="22" r="2.8" fill="#9F67FF"/>',
            '<circle cx="48" cy="54" r="16" fill="#FFFFFF" stroke="#630ED4" stroke-width="3"/>',
            '<path d="M38 55 C42 49, 52 59, 58 52" stroke="#7C3AED" stroke-width="2.6" stroke-linecap="round"/>',
            "</svg>",
            "</div>",
            '<div class="nc-appliance nc-appliance-3">',
            '<svg viewBox="0 0 96 96" width="84" height="84" fill="none" xmlns="http://www.w3.org/2000/svg">',
            '<path d="M20 74 H36 V50 C36 39, 44 32, 54 32 H64 C70 32, 74 36, 74 42 V46 H60 V42 C60 40, 58 39, 55 39 C49 39, 45 43, 45 50 V74" fill="#F3F2FE" stroke="#630ED4" stroke-width="3" stroke-linejoin="round"/>',
            '<line x1="28" y1="22" x2="48" y2="22" stroke="#630ED4" stroke-width="3" stroke-linecap="round"/>',
            '<line x1="38" y1="22" x2="38" y2="32" stroke="#630ED4" stroke-width="3" stroke-linecap="round"/>',
            '<path d="M67 56 C67 56, 74 65, 74 70 C74 74, 71 77, 67 77 C63 77, 60 74, 60 70 C60 65, 67 56, 67 56 Z" fill="#9F67FF" stroke="#630ED4" stroke-width="2.4"/>',
            "</svg>",
            "</div>",
            '<div class="nc-appliance nc-appliance-4">',
            '<svg viewBox="0 0 96 96" width="84" height="84" fill="none" xmlns="http://www.w3.org/2000/svg">',
            '<rect x="26" y="12" width="44" height="72" rx="10" fill="#F3F2FE" stroke="#630ED4" stroke-width="3"/>',
            '<line x1="26" y1="42" x2="70" y2="42" stroke="#630ED4" stroke-width="2.6"/>',
            '<line x1="34" y1="24" x2="34" y2="33" stroke="#7C3AED" stroke-width="3" stroke-linecap="round"/>',
            '<line x1="34" y1="52" x2="34" y2="66" stroke="#7C3AED" stroke-width="3" stroke-linecap="round"/>',
            "</svg>",
            "</div>",
            "</div>",
            '<div class="nc-loading-title">We are finding the best possible solution for you</div>',
            "</div>",
        ]
    )
    st.markdown(loading_html, unsafe_allow_html=True)

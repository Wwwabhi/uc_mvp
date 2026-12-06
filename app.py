"""Main Streamlit entry point for the Need Card MVP."""

from __future__ import annotations

import hashlib
from typing import Optional

import streamlit as st

from src.calendar_export import build_ics_reminder
from src.events import log_event
from src.llm_client import (
    MAX_INPUT_CHARS,
    AgentResult,
    analyze_need,
    build_professional_handoff,
    is_sound_followup_question,
    sanitize_user_input,
)
from src.rate_limit import check_rate_limit
from src.schemas import PLAIN_LANGUAGE_SOUND_OPTIONS, Category, Verdict
from src.storage import BrowserLogBridge, HomeLogEntry, build_log_entry
from ui.components import render_footer, render_home_log, render_need_card
from ui.styles import inject_styles

EXAMPLE_CHIPS: list[tuple[str, str]] = [
    ("AC noise", "My AC is making a noise and not cooling."),
    ("Leaking tap", "My bathroom tap keeps leaking even when turned off tightly."),
    ("Deep clean before guests", "Guests are arriving this weekend and my home needs a deep clean."),
]


def _init_session_state() -> None:
    defaults = {
        "need_text": "",
        "pending_followup": None,
        "followup_answer": "",
        "current_result": None,
        "current_need_source": "",
        "current_card_id": None,
        "saved_card_ids": set(),
        "logged_card_ids": set(),
        "query_cache": {},
        "request_count": 0,
        "last_request_ts": 0.0,
        "home_log": [],
        "_log_hydrated": False,
        "status_notice": None,
        "auto_submit_text": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _cache_key(text: str, followup: Optional[tuple[str, str]]) -> str:
    payload = f"{text.lower()}|{followup}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _run_triage(
    user_text: str,
    *,
    allow_follow_up: bool,
    followup_context: Optional[tuple[str, str]] = None,
) -> None:
    cleaned = sanitize_user_input(user_text)
    if not cleaned:
        st.session_state.status_notice = ("info", "Tell us briefly what needs fixing, or tap one of the examples.")
        return

    st.session_state.status_notice = None
    c_key = _cache_key(cleaned, followup_context)
    cached: Optional[AgentResult] = st.session_state.query_cache.get(c_key)

    if cached is not None:
        result = cached
    else:
        decision = check_rate_limit(
            st.session_state,
            ignore_cooldown=followup_context is not None,
        )
        if not decision.allowed:
            st.session_state.status_notice = (
                "warning",
                decision.reason or "Too many requests right now. Please wait a moment and try again.",
            )
            return

        with st.spinner("Checking what you need..."):
            result = analyze_need(
                cleaned,
                allow_follow_up=allow_follow_up,
                followup_context=followup_context,
            )

        if not result.error_fallback:
            st.session_state.query_cache[c_key] = result

    # Handle single follow-up question state machine
    if allow_follow_up and result.card and result.card.follow_up_question:
        options = list(result.card.follow_up_options)
        if not options and is_sound_followup_question(result.card.follow_up_question):
            options = list(PLAIN_LANGUAGE_SOUND_OPTIONS)
        st.session_state.pending_followup = {
            "original_input": cleaned,
            "question": result.card.follow_up_question,
            "options": [opt.model_dump() for opt in options],
        }
        st.session_state.current_result = None
        return

    st.session_state.pending_followup = None
    st.session_state.current_result = result
    st.session_state.current_need_source = cleaned
    st.session_state.current_card_id = c_key[:12]


def _escalate_current_card(*, reason_note: str, declined_self_check: bool, self_check_failed: bool) -> None:
    """Transition a self_check_first card onto the professional path without re-running triage_need."""
    current: Optional[AgentResult] = st.session_state.current_result
    if current is None or current.card is None:
        return

    with st.spinner("Preparing your provider summary and quote checklist..."):
        handoff_result = build_professional_handoff(
            st.session_state.current_need_source or current.card.need_summary,
            current.card,
            reason_note=reason_note,
            declined_self_check=declined_self_check,
            self_check_failed=self_check_failed,
        )
    st.session_state.current_result = handoff_result
    suffix = "declined" if declined_self_check else "failed"
    st.session_state.current_card_id = f"{st.session_state.current_card_id}_{suffix}"


def main() -> None:
    st.set_page_config(
        page_title="Need Card - Home Fix Triage",
        page_icon="🛠️",
        layout="centered",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    _init_session_state()

    log_bridge = BrowserLogBridge()
    log_entries = log_bridge.load(st.session_state)

    st.markdown(
        """
        <div class="nc-statusbar">
          <span>Home Triage</span>
          <span>Need Card MVP</span>
        </div>
        <div class="nc-appbar">
          <h1 class="nc-header-title">Need Card</h1>
          <p class="nc-header-sub">Describe what needs fixing at home. Get honest next steps before you book.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 3 Example Chips (1-tap immediate triage)
    chip_cols = st.columns(3)
    for idx, (chip_label, chip_prompt) in enumerate(EXAMPLE_CHIPS):
        with chip_cols[idx]:
            if st.button(chip_label, key=f"chip_{idx}", use_container_width=True):
                st.session_state.need_text = chip_prompt
                st.session_state.pending_followup = None
                st.session_state.auto_submit_text = chip_prompt

    # Main Input Form
    with st.form("need_input_form", clear_on_submit=False):
        user_input = st.text_area(
            "What needs fixing?",
            key="need_text",
            max_chars=MAX_INPUT_CHARS,
            height=96,
            placeholder="e.g., My AC is making a noise and not cooling since yesterday",
        )
        submitted = st.form_submit_button("Get my Need Card", type="primary", use_container_width=True)

    if st.session_state.auto_submit_text:
        prompt_to_run = st.session_state.auto_submit_text
        st.session_state.auto_submit_text = None
        _run_triage(prompt_to_run, allow_follow_up=True)
    elif submitted:
        _run_triage(user_input, allow_follow_up=True)

    # Friendly status/rate-limit notice
    if st.session_state.status_notice:
        level, msg = st.session_state.status_notice
        if level == "warning":
            st.warning(msg)
        else:
            st.info(msg)

    # Single Follow-Up Question State (at most 1 follow-up; sound choices use buttons)
    if st.session_state.pending_followup:
        pf = st.session_state.pending_followup
        st.info(f"**One quick question:** {pf['question']}")
        options = pf.get("options") or []

        if options:
            opt_cols = st.columns(2)
            for idx, opt in enumerate(options):
                label = str(opt.get("label", ""))
                hint = opt.get("hint")
                btn_text = f"{label} ({hint})" if hint else label
                with opt_cols[idx % 2]:
                    if st.button(btn_text, key=f"sound_opt_{idx}", use_container_width=True):
                        _run_triage(
                            pf["original_input"],
                            allow_follow_up=False,
                            followup_context=(pf["question"], btn_text),
                        )
                        st.rerun()
        else:
            with st.form("followup_form", clear_on_submit=True):
                answer = st.text_input(
                    "Your answer",
                    key="followup_answer",
                    max_chars=300,
                    placeholder="Type a short answer...",
                )
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    followup_submit = st.form_submit_button("Continue", type="primary", use_container_width=True)
                with col_b:
                    skip_submit = st.form_submit_button("Skip", use_container_width=True)

            if followup_submit and answer.strip():
                _run_triage(
                    pf["original_input"],
                    allow_follow_up=False,
                    followup_context=(pf["question"], answer.strip()),
                )
                st.rerun()
            elif skip_submit:
                _run_triage(
                    pf["original_input"],
                    allow_follow_up=False,
                    followup_context=(pf["question"], "Not sure / no extra details"),
                )
                st.rerun()

    # Render Result (NeedCard, standalone log/calendar tool action, or plain message)
    result: Optional[AgentResult] = st.session_state.current_result
    if result is not None:
        if result.card is not None:
            card_id = st.session_state.current_card_id or "card"
            if card_id not in st.session_state.logged_card_ids:
                log_event("card_shown")
                st.session_state.logged_card_ids.add(card_id)

            already_saved = card_id in st.session_state.saved_card_ids

            def _save_entry(entry: HomeLogEntry) -> None:
                log_bridge.save_entry(st.session_state, entry)
                st.session_state.saved_card_ids.add(card_id)

            render_need_card(
                result.card,
                card_id=card_id,
                already_saved=already_saved,
                on_save_log=_save_entry,
                on_not_comfortable=lambda: _escalate_current_card(
                    reason_note="Customer declined the self-check (not comfortable doing this).",
                    declined_self_check=True,
                    self_check_failed=False,
                ),
                on_self_check_failed=lambda: _escalate_current_card(
                    reason_note="Customer tried the self-check and it did not fix the issue.",
                    declined_self_check=False,
                    self_check_failed=True,
                ),
            )

        elif result.calendar_payload is not None:
            cal = result.calendar_payload
            title = str(cal.get("title") or "Home maintenance reminder")
            days = int(cal.get("interval_days") or 90)
            ics_bytes = build_ics_reminder(
                title=title,
                interval_days=days,
                description=cal.get("notes"),
            )
            st.success(f"Your calendar reminder is ready: **{title}** (in {days} days).")
            st.download_button(
                label="Download calendar reminder (.ics)",
                data=ics_bytes,
                file_name="need-card-reminder.ics",
                mime="text/calendar",
                use_container_width=True,
            )

        elif result.log_payload is not None:
            lp = result.log_payload
            entry = build_log_entry(
                summary=str(lp.get("summary") or "Home service completed"),
                category=str(lp.get("category") or Category.OTHER.value),
                verdict=Verdict.BOOK_PROFESSIONAL,
            )
            if st.button("Save this job to my home log", type="primary", use_container_width=True):
                log_bridge.save_entry(st.session_state, entry)
                st.success("Saved to your browser's home log.")
                st.rerun()

        elif result.plain_message:
            if result.error_fallback:
                st.warning(result.plain_message)
            else:
                st.info(result.plain_message)

    render_home_log(
        log_entries,
        on_reset=lambda: log_bridge.reset(st.session_state),
    )
    render_footer()


if __name__ == "__main__":
    main()

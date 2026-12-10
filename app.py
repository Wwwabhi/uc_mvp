"""Main Streamlit entry point for the Need Card MVP."""

from __future__ import annotations

import hashlib
import html
import importlib
import sys
from pathlib import Path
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
    resolve_provider,
    sanitize_user_input,
)
from src.prompts.v1_2 import PROMPT_VERSION
from src.rate_limit import check_rate_limit
from src.schemas import PLAIN_LANGUAGE_SOUND_OPTIONS, Category, Verdict
from src.storage import BrowserLogBridge, HomeLogEntry, build_log_entry


def _ensure_fresh_ui_modules() -> None:
    """Reload ui.* modules automatically when files change on disk (Streamlit Cloud hot-reload)."""
    styles_reloaded = False
    for mod_name in ("ui.styles", "ui.components"):
        already_loaded = mod_name in sys.modules
        mod = sys.modules[mod_name] if already_loaded else importlib.import_module(mod_name)
        mod_file = getattr(mod, "__file__", None)
        if not mod_file:
            continue
        try:
            mtime = Path(mod_file).stat().st_mtime
        except OSError:
            continue
        prev_mtime = getattr(mod, "_nc_loaded_mtime", None)
        if already_loaded and (prev_mtime != mtime or (mod_name == "ui.components" and styles_reloaded)):
            mod = importlib.reload(mod)
            if mod_name == "ui.styles":
                styles_reloaded = True
        setattr(mod, "_nc_loaded_mtime", mtime)


_ensure_fresh_ui_modules()
from ui.components import render_footer, render_home_log, render_loading_screen, render_need_card
from ui.styles import inject_styles

EXAMPLE_CHIPS: list[tuple[str, str]] = [
    ("AC noise", "My AC is making a noise and not cooling."),
    ("Leaking tap", "My bathroom tap keeps leaking even when turned off tightly."),
    ("Deep clean", "Guests are arriving this weekend and my home needs a deep clean."),
]

HERO_TAG_SVG = """
<svg viewBox="0 0 128 128" width="118" height="118" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <defs>
    <linearGradient id="tagBack" x1="0.1" y1="0" x2="0.9" y2="1">
      <stop offset="0%" stop-color="#6D28D9"/>
      <stop offset="100%" stop-color="#3B0764"/>
    </linearGradient>
    <linearGradient id="tagFront" x1="0.15" y1="0" x2="0.85" y2="1">
      <stop offset="0%" stop-color="#C084FC"/>
      <stop offset="48%" stop-color="#8B5CF6"/>
      <stop offset="100%" stop-color="#630ED4"/>
    </linearGradient>
    <filter id="tagDrop" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="6" stdDeviation="5" flood-color="#4C1D95" flood-opacity="0.22"/>
    </filter>
  </defs>
  <ellipse cx="66" cy="116" rx="28" ry="4" fill="#630ED4" opacity="0.16"/>
  <!-- Back layered purple tag -->
  <g transform="translate(8, 2)">
    <path d="M56 14 L82 14 C89 14 95 20 95 27 L95 92 C95 98 90 103 84 103 L40 103 C34 103 29 98 29 92 L29 36 C29 31 32 26 36 23 L48 16 C50 15 53 14 56 14 Z"
          fill="url(#tagBack)"/>
  </g>
  <!-- Front tilted purple tag with white outlined checklist -->
  <g transform="translate(-4, 2) rotate(-13 60 60)" filter="url(#tagDrop)">
    <path d="M51 14 L70 14 C73 14 76 15 78 17 L91 28 C94 31 96 35 96 39 L96 89 C96 96 90 102 83 102 L37 102 C30 102 24 96 24 89 L24 39 C24 35 26 31 29 28 L42 17 C44 15 47 14 51 14 Z"
          fill="url(#tagFront)"/>
    <circle cx="60" cy="27" r="4.8" fill="#F8F8F8"/>
    <!-- White outlined clipboard inside tag -->
    <g transform="translate(0, 2)">
      <rect x="39" y="42" width="42" height="44" rx="7" fill="none" stroke="#FFFFFF" stroke-width="3.2"/>
      <path d="M51 42 L51 39 C51 37 53 35.5 55 35.5 L65 35.5 C67 35.5 69 37 69 39 L69 42"
            fill="#8B5CF6" stroke="#FFFFFF" stroke-width="3" stroke-linejoin="round"/>
      <path d="M47 56.5 L50.5 60 L57 53" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
      <line x1="61" y1="57" x2="73" y2="57" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>
      <path d="M47 69.5 L50.5 73 L57 66" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
      <line x1="61" y1="70" x2="73" y2="70" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>
    </g>
  </g>
</svg>
""".strip()


MAX_CACHE_ENTRIES = 50


def _init_session_state() -> None:
    defaults = {
        "need_text": "",
        "pending_followup": None,
        "followup_answer": "",
        "current_result": None,
        "current_need_source": "",
        "current_followup_answer": "",
        "current_card_id": None,
        "saved_card_ids": set(),
        "logged_card_ids": set(),
        "query_cache": {},
        "request_count": 0,
        "last_request_ts": 0.0,
        "home_log": [],
        "_log_hydrated": False,
        "status_notice": None,
        "pending_job": None,
        "show_exit_feedback": False,
        "show_help": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _reset_to_home() -> None:
    st.session_state.need_text = ""
    st.session_state.pending_followup = None
    st.session_state.current_result = None
    st.session_state.current_need_source = ""
    st.session_state.current_followup_answer = ""
    st.session_state.current_card_id = None
    st.session_state.status_notice = None
    st.session_state.pending_job = None
    st.session_state.show_exit_feedback = False
    st.session_state.show_help = False


def _cache_key(text: str, followup: Optional[tuple[str, str]]) -> str:
    payload = f"{resolve_provider()}|{PROMPT_VERSION}|{text.lower()}|{followup}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _parse_interval_days(raw: object, default: int = 90) -> int:
    try:
        return max(1, min(int(raw), 730))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _run_triage(
    user_text: str,
    *,
    allow_follow_up: bool,
    followup_context: Optional[tuple[str, str]] = None,
    show_spinner: bool = True,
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

        if show_spinner:
            with st.spinner("Checking what you need..."):
                result = analyze_need(
                    cleaned,
                    allow_follow_up=allow_follow_up,
                    followup_context=followup_context,
                )
        else:
            result = analyze_need(
                cleaned,
                allow_follow_up=allow_follow_up,
                followup_context=followup_context,
            )

        if result.error_fallback:
            st.session_state.last_request_ts = 0.0
            st.session_state.request_count = max(0, int(st.session_state.request_count) - 1)
        else:
            cache = st.session_state.query_cache
            if len(cache) >= MAX_CACHE_ENTRIES and c_key not in cache:
                cache.pop(next(iter(cache)))
            cache[c_key] = result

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
    st.session_state.current_followup_answer = str(followup_context[1]) if followup_context else ""
    st.session_state.current_card_id = c_key[:12]


def _escalate_current_card(
    *,
    reason_note: str,
    declined_self_check: bool,
    self_check_failed: bool,
    show_spinner: bool = True,
) -> None:
    """Transition a self_check_first card onto the professional path without re-running triage_need."""
    current: Optional[AgentResult] = st.session_state.current_result
    if current is None or current.card is None:
        return

    if show_spinner:
        with st.spinner("Preparing your provider summary and quote checklist..."):
            handoff_result = build_professional_handoff(
                st.session_state.current_need_source or current.card.need_summary,
                current.card,
                reason_note=reason_note,
                declined_self_check=declined_self_check,
                self_check_failed=self_check_failed,
            )
    else:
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


def _schedule_triage(
    user_text: str,
    *,
    allow_follow_up: bool,
    followup_context: Optional[tuple[str, str]] = None,
) -> None:
    """Validate/rate-limit quickly and hand off to the dedicated Loading Screen."""
    cleaned = sanitize_user_input(user_text)
    if not cleaned:
        st.session_state.status_notice = ("info", "Tell us briefly what needs fixing, or tap one of the examples.")
        st.rerun()

    st.session_state.status_notice = None
    st.session_state.pending_followup = None
    st.session_state.show_help = False
    st.session_state.pending_job = {
        "kind": "triage",
        "text": cleaned,
        "allow_follow_up": allow_follow_up,
        "followup_context": list(followup_context) if followup_context else None,
    }
    st.rerun()


def _schedule_handoff(*, reason_note: str, declined_self_check: bool, self_check_failed: bool) -> None:
    """Transition self-check decline/failure through the dedicated Loading Screen."""
    st.session_state.pending_job = {
        "kind": "handoff",
        "reason_note": reason_note,
        "declined_self_check": declined_self_check,
        "self_check_failed": self_check_failed,
    }
    st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="Need Card - Home Triage",
        page_icon="🛠️",
        layout="centered",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    _init_session_state()

    # ------------------------------------------------------------------
    # Dedicated Loading Screen while triage or handoff runs
    # ------------------------------------------------------------------
    if st.session_state.pending_job is not None:
        job = st.session_state.pending_job
        st.session_state.pending_job = None
        render_loading_screen()
        if job.get("kind") == "triage":
            ctx_raw = job.get("followup_context")
            ctx = (str(ctx_raw[0]), str(ctx_raw[1])) if ctx_raw else None
            _run_triage(
                str(job["text"]),
                allow_follow_up=bool(job.get("allow_follow_up", True)),
                followup_context=ctx,
                show_spinner=False,
            )
        elif job.get("kind") == "handoff":
            _escalate_current_card(
                reason_note=str(job["reason_note"]),
                declined_self_check=bool(job.get("declined_self_check", False)),
                self_check_failed=bool(job.get("self_check_failed", False)),
                show_spinner=False,
            )
        st.rerun()

    result: Optional[AgentResult] = st.session_state.current_result

    # ------------------------------------------------------------------
    # Screen 2: Dedicated Result Screen with top Back icon & Need Card
    # ------------------------------------------------------------------
    if result is not None:
        with st.container():
            st.markdown('<span class="nc-topbar-scope"></span>', unsafe_allow_html=True)
            bar_left, bar_mid, bar_right = st.columns([1, 4, 1])
            with bar_left:
                if st.button("", icon=":material/arrow_back:", key="result_back_btn", help="Back to Home"):
                    card_id = st.session_state.current_card_id or "card"
                    already_voted = (
                        result.card is None
                        or st.session_state.get(f"helpful_vote_{card_id}") is not None
                    )
                    if already_voted:
                        _reset_to_home()
                    else:
                        st.session_state.show_exit_feedback = True
                    st.rerun()
            with bar_mid:
                st.markdown('<div class="nc-topbar-title">Your Need Card</div>', unsafe_allow_html=True)
            with bar_right:
                if st.button("", icon=":material/help:", key="help_btn", help="Help"):
                    st.session_state.show_help = not st.session_state.show_help

        if st.session_state.show_help:
            st.info(
                "**How Need Card works**\n"
                "- Tells you honestly if a safe self-check or waiting is enough.\n"
                "- Flags urgent safety hazards first with zero DIY steps.\n"
                "- Builds a neutral summary and quote checklist you can copy to any provider. "
                "Never books services, quotes prices, or stores your text."
            )

        if st.session_state.status_notice:
            level, msg = st.session_state.status_notice
            if level == "warning":
                st.warning(msg)
            else:
                st.info(msg)

        log_bridge = BrowserLogBridge()
        log_entries = log_bridge.load(st.session_state)

        st.markdown('<span class="nc-result-scope"></span>', unsafe_allow_html=True)
        if st.session_state.current_need_source:
            followup_chip = ""
            if st.session_state.current_followup_answer:
                followup_chip = (
                    '<div class="nc-question-followup">'
                    f"Detail: {html.escape(st.session_state.current_followup_answer)}"
                    "</div>"
                )
            st.markdown(
                '<div class="nc-question-card">'
                '<div class="nc-question-eyebrow">Your question</div>'
                f'<div class="nc-question-text">{html.escape(st.session_state.current_need_source)}</div>'
                f"{followup_chip}"
                "</div>",
                unsafe_allow_html=True,
            )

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
                on_not_comfortable=lambda: _schedule_handoff(
                    reason_note="Customer declined the self-check (not comfortable doing this).",
                    declined_self_check=True,
                    self_check_failed=False,
                ),
                on_self_check_failed=lambda: _schedule_handoff(
                    reason_note="Customer tried the self-check and it did not fix the issue.",
                    declined_self_check=False,
                    self_check_failed=True,
                ),
            )
        elif result.calendar_payload is not None:
            cal = result.calendar_payload
            title = str(cal.get("title") or "Home maintenance reminder")
            days = _parse_interval_days(cal.get("interval_days"), default=90)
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
            log_id = st.session_state.current_card_id or "log"
            summary_str = str(lp.get("summary") or "Home service completed")
            inferred_verdict = (
                Verdict.SELF_CHECK_FIRST
                if any(w in summary_str.lower() for w in ("aerator", "battery", "batteries", "filter", "self-check", "turntable", "mcb"))
                else Verdict.BOOK_PROFESSIONAL
            )
            entry = build_log_entry(
                summary=summary_str,
                category=str(lp.get("category") or Category.OTHER.value),
                verdict=inferred_verdict,
            )
            if log_id in st.session_state.saved_card_ids:
                st.success("Saved to your browser's home log.")
            elif st.button("Save this job to my home log", type="primary", use_container_width=True):
                log_bridge.save_entry(st.session_state, entry)
                st.session_state.saved_card_ids.add(log_id)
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

        if st.session_state.show_exit_feedback and result.card is not None:
            card_id = st.session_state.current_card_id or "card"
            helpful_key = f"helpful_vote_{card_id}"
            st.markdown('<div class="nc-sheet-backdrop"></div>', unsafe_allow_html=True)
            with st.container():
                st.markdown('<span class="nc-sheet-scope"></span>', unsafe_allow_html=True)
                st.markdown('<div class="nc-sheet-handle"></div>', unsafe_allow_html=True)
                hdr_left, hdr_right = st.columns([6, 1])
                with hdr_left:
                    st.markdown(
                        '<div class="nc-sheet-header">'
                        '<div class="nc-sheet-eyebrow">Quick feedback</div>'
                        '<div class="nc-sheet-question">Was this helpful?</div>'
                        "</div>",
                        unsafe_allow_html=True,
                    )
                with hdr_right:
                    if st.button("✕", key="close_sheet_btn", help="Skip and go back"):
                        _reset_to_home()
                        st.rerun()

                col_fb1, col_fb2 = st.columns(2)
                with col_fb1:
                    if st.button("Helpful", key="sheet_helpful_yes", use_container_width=True):
                        st.session_state[helpful_key] = "yes"
                        log_event("helpful_yes")
                        _reset_to_home()
                        st.rerun()
                with col_fb2:
                    if st.button("Not helpful", key="sheet_helpful_no", use_container_width=True):
                        st.session_state[helpful_key] = "no"
                        log_event("helpful_no")
                        _reset_to_home()
                        st.rerun()
                if st.button("Skip and go back", key="sheet_helpful_skip", use_container_width=True):
                    _reset_to_home()
                    st.rerun()
        return

    # ------------------------------------------------------------------
    # Screen 1: Home Triage Screen (+ Follow-Up Bottom Sheet overlay)
    # ------------------------------------------------------------------
    # Unified grey top 1/3 region (top app bar + #630ED4 title + SVG illustration)
    with st.container():
        st.markdown('<span class="nc-hero-scope"></span>', unsafe_allow_html=True)
        bar_left, bar_mid, bar_right = st.columns([1, 4, 1])
        with bar_left:
            if st.button("", icon=":material/arrow_back:", key="back_btn", help="Go back"):
                _reset_to_home()
                st.rerun()
        with bar_right:
            if st.button("", icon=":material/help:", key="help_btn", help="Help"):
                st.session_state.show_help = not st.session_state.show_help

        st.markdown(
            f"""
            <div class="nc-hero-wrap">
              <div class="nc-hero-grid">
                <div class="nc-hero-copy">
                  <h1 class="nc-hero-title" style="color: #630ED4 !important;">Need Card</h1>
                  <p class="nc-hero-sub">Describe what needs fixing at home. Get honest next steps before you book.</p>
                </div>
                <div class="nc-hero-art">{HERO_TAG_SVG}</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if st.session_state.show_help:
        st.info(
            "**How Need Card works**\n"
            "- Tells you honestly if a safe self-check or waiting is enough.\n"
            "- Flags urgent safety hazards first with zero DIY steps.\n"
            "- Builds a neutral summary and quote checklist you can copy to any provider. "
            "Never books services, quotes prices, or stores your text."
        )

    is_initial_screen = (
        st.session_state.current_result is None
        and not st.session_state.show_help
        and not st.session_state.status_notice
    )
    if is_initial_screen:
        st.markdown('<div class="nc-spacer"></div>', unsafe_allow_html=True)

    # 3 Pill Example Chips (1-tap immediate triage)
    chip_cols = st.columns(3)
    for idx, (chip_label, chip_prompt) in enumerate(EXAMPLE_CHIPS):
        with chip_cols[idx]:
            if st.button(chip_label, key=f"chip_{idx}", use_container_width=True):
                st.session_state.need_text = chip_prompt
                _schedule_triage(chip_prompt, allow_follow_up=True)

    # Bottom Input Form (inline send icon inside textarea; no separate bottom CTA bar)
    with st.form("need_input_form", clear_on_submit=False):
        user_input = st.text_area(
            "What needs fixing?",
            label_visibility="collapsed",
            key="need_text",
            max_chars=MAX_INPUT_CHARS,
            height=96,
            placeholder="e.g., My AC is making a noise and not cooling since yesterday",
        )
        submitted = st.form_submit_button("", icon=":material/arrow_upward:", type="primary")

    if submitted:
        _schedule_triage(user_input, allow_follow_up=True)

    # Friendly status/rate-limit notice
    if st.session_state.status_notice:
        level, msg = st.session_state.status_notice
        if level == "warning":
            st.warning(msg)
        else:
            st.info(msg)

    log_bridge = BrowserLogBridge()
    log_entries = log_bridge.load(st.session_state)

    render_home_log(
        log_entries,
        on_reset=lambda: log_bridge.reset(st.session_state),
    )
    render_footer()

    # Single Follow-Up Question Bottom Sheet (at most 1 follow-up; sound choices use buttons)
    if st.session_state.pending_followup:
        pf = st.session_state.pending_followup
        st.markdown('<div class="nc-sheet-backdrop"></div>', unsafe_allow_html=True)
        with st.container():
            st.markdown('<span class="nc-sheet-scope"></span>', unsafe_allow_html=True)
            st.markdown('<div class="nc-sheet-handle"></div>', unsafe_allow_html=True)
            hdr_left, hdr_right = st.columns([6, 1])
            with hdr_left:
                st.markdown(
                    '<div class="nc-sheet-header">'
                    '<div class="nc-sheet-eyebrow">One quick question</div>'
                    f'<div class="nc-sheet-question">{html.escape(str(pf["question"]))}</div>'
                    "</div>",
                    unsafe_allow_html=True,
                )
            with hdr_right:
                if st.button("✕", key="close_sheet_btn", help="Close"):
                    st.session_state.pending_followup = None
                    st.rerun()

            options = pf.get("options") or []
            if options:
                for idx, opt in enumerate(options):
                    label = str(opt.get("label", ""))
                    hint = opt.get("hint")
                    btn_text = f"{label} ({hint})" if hint else label
                    if st.button(btn_text, key=f"sound_opt_{idx}", use_container_width=True):
                        _schedule_triage(
                            pf["original_input"],
                            allow_follow_up=False,
                            followup_context=(pf["question"], btn_text),
                        )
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
                    _schedule_triage(
                        pf["original_input"],
                        allow_follow_up=False,
                        followup_context=(pf["question"], answer.strip()),
                    )
                elif skip_submit:
                    _schedule_triage(
                        pf["original_input"],
                        allow_follow_up=False,
                        followup_context=(pf["question"], "Not sure / no extra details"),
                    )


if __name__ == "__main__":
    main()

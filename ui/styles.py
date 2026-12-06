"""Mobile-first CSS matching the Need Card Material-violet design inside a fixed phone frame."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from src.schemas import Urgency, Verdict


@dataclass(frozen=True)
class VerdictBadge:
    icon: str
    label: str
    bg: str
    border: str
    text: str


VERDICT_STYLES: dict[Verdict, VerdictBadge] = {
    Verdict.NO_SERVICE_NEEDED: VerdictBadge(
        icon="✅",
        label="No service needed",
        bg="#ECFDF5",
        border="#10B981",
        text="#065F46",
    ),
    Verdict.SELF_CHECK_FIRST: VerdictBadge(
        icon="🔧",
        label="Try self-check first",
        bg="#FFFBEB",
        border="#F59E0B",
        text="#92400E",
    ),
    Verdict.BOOK_PROFESSIONAL: VerdictBadge(
        icon="🧑‍🔧",
        label="Book a professional",
        bg="#F3F2FE",
        border="#630ED4",
        text="#3B1E6F",
    ),
    Verdict.URGENT_PROFESSIONAL: VerdictBadge(
        icon="🚨",
        label="Urgent: stop use & call a pro",
        bg="#FFDAD6",
        border="#BA1A1A",
        text="#93000A",
    ),
}

URGENCY_LABELS: dict[Urgency, str] = {
    Urgency.NOW: "Urgency: Now",
    Urgency.SOON: "Urgency: Soon",
    Urgency.CAN_WAIT: "Urgency: Can wait",
}

GLOBAL_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

  #MainMenu, footer, header[data-testid="stHeader"] {
    visibility: hidden;
    height: 0;
  }

  /* Plain white backdrop outside the phone frame on desktop */
  html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
    background: #FFFFFF !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  }

  @media (min-width: 540px) {
    [data-testid="stMain"] {
      height: 100vh !important;
      min-height: 100vh !important;
      display: flex !important;
      align-items: center !important;
      justify-content: center !important;
      padding: 0 !important;
      overflow: hidden !important;
    }
  }

  /* Fixed phone hardware frame; inner content scrolls inside safe-area padding */
  [data-testid="stMainBlockContainer"],
  .block-container {
    position: relative !important;
    max-width: 391px !important;
    width: 100% !important;
    height: 780px !important;
    max-height: calc(100vh - 20px) !important;
    flex: none !important;
    display: flex !important;
    flex-direction: column !important;
    margin: 0 auto !important;
    background: #FFFFFF !important;
    border: 11px solid #0F172A !important;
    border-radius: 44px !important;
    box-shadow: none !important;
    padding: 0 0 18px 0 !important;
    overflow: hidden !important;
    transform: scale(0.95) !important;
    transform-origin: center center !important;
  }

  /* Phone speaker / Dynamic Island pill */
  .block-container::before {
    content: "";
    position: absolute;
    top: 10px;
    left: 50%;
    transform: translateX(-50%);
    width: 102px;
    height: 22px;
    background: #0F172A;
    border-radius: 999px;
    z-index: 20;
  }

  /* Phone home gesture bar */
  .block-container::after {
    content: "";
    position: absolute;
    bottom: 9px;
    left: 50%;
    transform: translateX(-50%);
    width: 114px;
    height: 4px;
    background: #94A3B8;
    border-radius: 999px;
    opacity: 0.7;
    z-index: 20;
  }

  /* Scrollable inner phone viewport with consistent 20px left/right gutters */
  [data-testid="stMainBlockContainer"] > div,
  .block-container > div {
    flex: 1 1 auto !important;
    min-height: 0 !important;
    height: 100% !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    padding: 0 1.25rem 1.25rem 1.25rem !important;
    scrollbar-width: thin;
  }

  /* Tighten default Streamlit vertical gaps inside the phone screen */
  [data-testid="stVerticalBlock"] {
    gap: 0.55rem !important;
  }

  /* Edge-to-edge native fit on actual phones */
  @media (max-width: 539px) {
    [data-testid="stAppViewContainer"],
    [data-testid="stApp"] {
      background: #FFFFFF !important;
    }
    [data-testid="stMain"] {
      height: auto !important;
      overflow: visible !important;
    }
    [data-testid="stMainBlockContainer"],
    .block-container {
      max-width: 100% !important;
      height: auto !important;
      max-height: none !important;
      min-height: 100vh !important;
      margin: 0 !important;
      border: none !important;
      border-radius: 0 !important;
      box-shadow: none !important;
      padding: 0.75rem 0 2rem 0 !important;
      overflow: visible !important;
      transform: none !important;
    }
    [data-testid="stMainBlockContainer"] > div,
    .block-container > div {
      height: auto !important;
      overflow: visible !important;
      padding: 0 0.9rem 1rem 0.9rem !important;
    }
    .block-container::before,
    .block-container::after {
      display: none !important;
    }
    [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) {
      padding-top: 0.65rem !important;
    }
    .nc-spacer {
      height: 96px !important;
    }
  }

  /* Take non-visual style/marker/localStorage slots out of flex flow so top hero sits flush */
  [data-testid="stElementContainer"]:has(style),
  [data-testid="stElementContainer"]:has(.nc-hero-scope),
  .st-key-nc_ls_read {
    position: absolute !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
  }

  /* Full-bleed grey top 1/3 region ONLY (never match outer root stVerticalBlock containing form) */
  [data-testid="stLayoutWrapper"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) {
    max-width: none !important;
    width: calc(100% + 2.5rem) !important;
    margin-left: -1.25rem !important;
    margin-right: -1.25rem !important;
    overflow: visible !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) {
    background: #F8F8F8 !important;
    max-width: none !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 2.75rem 1.25rem 1.45rem 1.25rem !important;
    border-bottom: 1px solid #EFEFF4 !important;
  }

  /* Icon buttons strictly scoped by widget key */
  .st-key-back_btn button {
    width: 38px !important;
    min-width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    border-radius: 9999px !important;
    padding: 0 !important;
    font-size: 1.15rem !important;
    background: transparent !important;
    border: none !important;
    color: #1A1B23 !important;
    box-shadow: none !important;
  }

  .st-key-back_btn button:hover {
    background: #EDEDF9 !important;
  }

  .st-key-help_btn {
    display: flex !important;
    justify-content: flex-end !important;
  }

  .st-key-help_btn button {
    width: 38px !important;
    min-width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    border-radius: 9999px !important;
    padding: 0 !important;
    font-size: 0.95rem !important;
    font-weight: 600 !important;
    background: #FFFFFF !important;
    border: 1px solid #C4C5D7 !important;
    color: #434655 !important;
    box-shadow: none !important;
  }

  .st-key-help_btn button:hover {
    background: #F3F2FE !important;
    border-color: #630ED4 !important;
    color: #630ED4 !important;
  }

  .nc-hero-grid {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding-top: 1.25rem;
  }

  .nc-hero-copy {
    flex: 1;
    min-width: 0;
  }

  .nc-hero-wrap h1.nc-hero-title,
  h1.nc-hero-title {
    font-family: 'Inter', sans-serif !important;
    font-size: 1.9rem !important;
    font-weight: 700 !important;
    line-height: 1.15 !important;
    letter-spacing: -0.4px !important;
    color: #630ED4 !important;
    margin: 0 0 0.4rem 0 !important;
    padding: 0 !important;
  }

  .nc-hero-sub {
    font-size: 0.87rem;
    line-height: 1.42;
    color: #434655;
    margin: 0;
  }

  .nc-hero-art {
    width: 94px;
    height: 94px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  /* Pill-shaped example chips strictly scoped by widget keys */
  .st-key-chip_0 button,
  .st-key-chip_1 button,
  .st-key-chip_2 button {
    border-radius: 9999px !important;
    border: 1px solid #C4C5D7 !important;
    background: #FFFFFF !important;
    color: #1A1B23 !important;
    font-size: 0.76rem !important;
    font-weight: 600 !important;
    min-height: 36px !important;
    height: auto !important;
    padding: 0.32rem 0.45rem !important;
    box-shadow: none !important;
  }

  .st-key-chip_0 button:hover,
  .st-key-chip_1 button:hover,
  .st-key-chip_2 button:hover {
    background: #F3F2FE !important;
    border-color: #630ED4 !important;
    color: #630ED4 !important;
  }

  /* Clean borderless form wrapper matching docked bottom sheet look */
  [data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
  }

  /* Clean single-border textarea matching outline-variant #C4C5D7 & 12px radius */
  [data-testid="stTextArea"] [data-baseweb="textarea"],
  [data-testid="stTextArea"] [data-baseweb="base-input"] {
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
  }

  [data-testid="stTextArea"] textarea {
    border-radius: 12px !important;
    border: 1px solid #C4C5D7 !important;
    background: #FFFFFF !important;
    color: #1A1B23 !important;
    font-size: 0.88rem !important;
    padding: 0.7rem 0.85rem !important;
  }

  [data-testid="stTextArea"] textarea:focus {
    border-color: #630ED4 !important;
    box-shadow: 0 0 0 1px #630ED4 !important;
  }

  /* Primary dark charcoal CTA button matching inverse-surface #2E3039 */
  [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"],
  [data-testid="stFormSubmitButton"] > button {
    background: #2E3039 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 12px !important;
    min-height: 48px !important;
    font-size: 0.94rem !important;
    font-weight: 600 !important;
    box-shadow: none !important;
  }

  [data-testid="stFormSubmitButton"] > button:hover {
    background: #1A1B23 !important;
  }

  /* Standard secondary buttons */
  .stButton > button, .stDownloadButton > button {
    min-height: 44px;
    height: auto !important;
    border-radius: 12px;
    font-weight: 600;
    font-size: 0.85rem;
    line-height: 1.25 !important;
    padding: 0.45rem 0.65rem;
    white-space: normal !important;
    word-break: break-word !important;
    border: 1px solid #C4C5D7;
    color: #1A1B23;
    background: #FFFFFF;
  }

  .stButton > button:hover, .stDownloadButton > button:hover {
    border-color: #630ED4;
    background: #F3F2FE;
    color: #630ED4;
  }

  .stButton > button p, .stDownloadButton > button p {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
  }

  /* Open breathing space on initial screen to dock input & CTA toward bottom */
  [data-testid="stMainBlockContainer"] > div:has(.nc-spacer),
  .block-container > div:has(.nc-spacer) {
    padding-bottom: 0.45rem !important;
  }

  .nc-spacer {
    height: 186px;
  }

  .nc-card {
    background: #FFFFFF;
    border: 1px solid #E2E1ED;
    border-radius: 16px;
    padding: 1rem 1.05rem;
    margin-top: 0.65rem;
  }

  .nc-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.72rem;
    border-radius: 999px;
    font-size: 0.84rem;
    font-weight: 700;
    margin-bottom: 0.6rem;
  }

  .nc-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-bottom: 0.65rem;
  }

  .nc-chip {
    background: #F3F2FE;
    color: #3B1E6F;
    border: 1px solid #E0E1F4;
    border-radius: 999px;
    padding: 0.16rem 0.55rem;
    font-size: 0.76rem;
    font-weight: 600;
  }

  .nc-summary {
    font-size: 0.96rem;
    font-weight: 600;
    color: #1A1B23;
    line-height: 1.42;
    margin: 0.15rem 0 0 0;
  }

  .nc-safety {
    background: #FFDAD6;
    border-left: 4px solid #BA1A1A;
    color: #93000A;
    padding: 0.7rem 0.85rem;
    border-radius: 8px;
    margin-top: 0.8rem;
    font-size: 0.88rem;
    line-height: 1.42;
  }

  .nc-section-title {
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #434655;
    font-weight: 700;
    margin-top: 0.85rem;
    margin-bottom: 0.25rem;
  }

  .nc-brief-box {
    background: #F8F8F8;
    border: 1px solid #C4C5D7;
    border-radius: 10px;
    padding: 0.75rem 0.85rem;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.82rem;
    color: #1A1B23;
    white-space: pre-wrap;
    line-height: 1.48;
  }

  .nc-confidence {
    margin-top: 0.8rem;
    padding-top: 0.65rem;
    border-top: 1px solid #E2E1ED;
    font-size: 0.82rem;
    color: #434655;
  }

  .nc-footer {
    margin-top: 1rem;
    padding-top: 0.75rem;
    border-top: 1px solid #E2E1ED;
    font-size: 0.74rem;
    color: #434655;
    text-align: center;
    line-height: 1.45;
  }
</style>
"""


def inject_styles() -> None:
    """Apply phone-frame and Material-violet Need Card styles."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

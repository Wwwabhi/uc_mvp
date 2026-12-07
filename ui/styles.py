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
  @import url('https://fonts.googleapis.com/css2?family=Nunito+Sans:opsz,wght@6..12,400;6..12,500;6..12,600;6..12,700;6..12,800&display=swap');

  #MainMenu, footer, header[data-testid="stHeader"] {
    visibility: hidden;
    height: 0;
  }

  /* Plain white backdrop outside the phone frame on desktop */
  html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
    background: #FFFFFF !important;
    font-family: 'Nunito Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
  }

  [data-testid="stMainBlockContainer"] h1,
  [data-testid="stMainBlockContainer"] h2,
  [data-testid="stMainBlockContainer"] h3,
  [data-testid="stMainBlockContainer"] p,
  [data-testid="stMainBlockContainer"] span:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]):not([translate="no"]),
  [data-testid="stMainBlockContainer"] div,
  [data-testid="stMainBlockContainer"] label,
  [data-testid="stMainBlockContainer"] input,
  [data-testid="stMainBlockContainer"] textarea,
  [data-testid="stMainBlockContainer"] button,
  [data-testid="stMainBlockContainer"] li {
    font-family: 'Nunito Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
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
    z-index: 35;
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
    z-index: 35;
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

  /* Consistent 8px vertical & horizontal rhythm inside the phone screen */
  [data-testid="stVerticalBlock"] {
    gap: 8px !important;
  }

  [data-testid="stHorizontalBlock"] {
    gap: 8px !important;
  }

  [data-testid="stMarkdownContainer"] {
    margin-bottom: 0 !important;
  }

  [data-testid="stMarkdownContainer"] p {
    margin-bottom: 4px !important;
  }

  [data-testid="stMarkdownContainer"] p:last-child {
    margin-bottom: 0 !important;
  }

  [data-testid="stExpander"] {
    margin: 0 !important;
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
    [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])),
    [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) {
      padding-top: 0.65rem !important;
    }
    .nc-spacer {
      min-height: 64px !important;
    }
  }

  /* Take non-visual style/marker/localStorage slots out of flex flow so top hero & sheet sit flush */
  [data-testid="stElementContainer"]:has(style),
  [data-testid="stElementContainer"]:has(.nc-hero-scope),
  [data-testid="stElementContainer"]:has(.nc-topbar-scope),
  [data-testid="stElementContainer"]:has(.nc-result-scope),
  [data-testid="stElementContainer"]:has(.nc-sheet-scope),
  .st-key-nc_ls_read {
    position: absolute !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
  }

  /* Full-bleed grey top 1/3 region & sticky result top app bar ONLY */
  [data-testid="stLayoutWrapper"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])),
  [data-testid="stLayoutWrapper"]:has(.nc-topbar-scope):not(:has(.nc-footer)) {
    max-width: none !important;
    width: calc(100% + 2.5rem) !important;
    margin-left: -1.25rem !important;
    margin-right: -1.25rem !important;
    overflow: visible !important;
  }

  [data-testid="stLayoutWrapper"]:has(.nc-topbar-scope):not(:has(.nc-footer)) {
    position: sticky !important;
    top: 0 !important;
    z-index: 20 !important;
  }

  [class*="st-key-copy_cmp_"],
  [class*="st-key-copy_cmp_"] > div,
  [class*="st-key-copy_cmp_"] iframe {
    width: 100% !important;
    max-width: 100% !important;
    display: block !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) {
    background: #F8F8F8 !important;
    max-width: none !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 2.75rem 1.25rem 1.5rem 1.25rem !important;
    border-bottom: 1px solid #EFEFF4 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) {
    background: #F8F8F8 !important;
    max-width: none !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 2.75rem 1.25rem 0.75rem 1.25rem !important;
    border-bottom: 1px solid #EFEFF4 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) [data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
  }

  .nc-topbar-title {
    font-size: 1rem;
    font-weight: 700;
    color: #1A1B23;
    text-align: center;
    line-height: 1.2;
  }

  /* Icon buttons strictly scoped by widget key */
  .st-key-back_btn button,
  .st-key-result_back_btn button {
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

  .st-key-back_btn button:hover,
  .st-key-result_back_btn button:hover {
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
    font-family: 'Nunito Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 1.9rem !important;
    font-weight: 800 !important;
    line-height: 1.15 !important;
    letter-spacing: -0.4px !important;
    color: #630ED4 !important;
    margin: 0 0 8px 0 !important;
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

  [data-testid="stMainBlockContainer"] > div:has(.nc-spacer),
  .block-container > div:has(.nc-spacer) {
    display: flex !important;
    flex-direction: column !important;
    padding-bottom: 0.85rem !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):has(.nc-spacer) {
    flex: 1 1 auto !important;
    min-height: 100% !important;
    height: auto !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):has(.nc-spacer) > * {
    flex: 0 0 auto !important;
    min-height: 0 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):has(.nc-spacer) > *:has(.nc-spacer) {
    flex: 1 1 auto !important;
    min-height: 24px !important;
  }

  .nc-spacer {
    min-height: 24px;
  }

  .nc-question-card {
    background: #F8F8F8;
    border: 1px solid #E2E1ED;
    border-radius: 14px;
    padding: 12px 14px;
    margin-top: 4px;
    margin-bottom: 4px;
  }

  .nc-question-eyebrow {
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #630ED4;
    margin-bottom: 4px;
  }

  .nc-question-text {
    font-size: 0.94rem;
    font-weight: 600;
    line-height: 1.42;
    color: #1A1B23;
  }

  .nc-question-followup {
    display: inline-block;
    margin-top: 8px;
    background: #F3F2FE;
    color: #3B1E6F;
    border: 1px solid #E0E1F4;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 0.75rem;
    font-weight: 600;
  }

  .nc-card {
    background: #FFFFFF;
    border: 1px solid #E2E1ED;
    border-radius: 16px;
    padding: 16px;
    margin-top: 4px;
  }

  .nc-badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 0.85rem;
    font-weight: 700;
    margin-bottom: 8px;
  }

  .nc-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 8px;
  }

  .nc-chip {
    background: #F3F2FE;
    color: #3B1E6F;
    border: 1px solid #E0E1F4;
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 0.76rem;
    font-weight: 600;
  }

  .nc-summary {
    font-size: 0.96rem;
    font-weight: 600;
    color: #1A1B23;
    line-height: 1.45;
    margin: 0;
  }

  .nc-safety {
    background: #FFDAD6;
    border-left: 4px solid #BA1A1A;
    color: #93000A;
    padding: 10px 12px;
    border-radius: 8px;
    margin-top: 8px;
    font-size: 0.88rem;
    line-height: 1.42;
  }

  .nc-section-title {
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #434655;
    font-weight: 700;
    margin-top: 20px;
    margin-bottom: 0;
  }

  .nc-section-title--spaced {
    margin-top: 32px;
  }

  .nc-section-gap {
    height: 8px;
  }

  .nc-brief-box {
    background: #F8F8F8;
    border: 1px solid #C4C5D7;
    border-radius: 12px;
    padding: 12px;
    font-family: 'Nunito Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 0.85rem;
    color: #1A1B23;
    white-space: pre-wrap;
    line-height: 1.48;
  }

  .nc-confidence {
    margin-top: 20px;
    padding-top: 16px;
    border-top: 1px solid #E2E1ED;
    font-size: 0.82rem;
    color: #434655;
  }

  .nc-footer {
    margin-top: 20px;
    padding-top: 14px;
    border-top: 1px solid #E2E1ED;
    font-size: 0.74rem;
    color: #434655;
    text-align: center;
    line-height: 1.45;
  }

  /* Follow-Up Bottom Sheet + Dark Blurred Backdrop */
  @keyframes ncSheetSlideUp {
    from {
      transform: translateY(28px);
      opacity: 0.85;
    }
    to {
      transform: translateY(0);
      opacity: 1;
    }
  }

  [data-testid="stMainBlockContainer"]:has(.nc-sheet-scope) > div,
  .block-container:has(.nc-sheet-scope) > div {
    overflow: hidden !important;
  }

  [data-testid="stMainBlockContainer"]:has(.nc-sheet-scope) > div,
  [data-testid="stMainBlockContainer"]:has(.nc-sheet-scope) > div > *,
  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):has(.nc-sheet-scope),
  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):has(.nc-sheet-scope) {
    position: static !important;
  }

  [data-testid="stMainBlockContainer"]:has(.nc-sheet-scope) [data-testid="stLayoutWrapper"]:has(.nc-topbar-scope) {
    position: static !important;
    z-index: 1 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):has(.nc-sheet-scope) > *:not(:has(.nc-sheet-backdrop)):not(:has(.nc-sheet-scope)),
  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):has(.nc-sheet-scope) > *:not(:has(.nc-sheet-backdrop)):not(:has(.nc-sheet-scope)) {
    filter: blur(3px) brightness(0.78) !important;
    pointer-events: none !important;
    transition: filter 160ms ease !important;
  }

  [data-testid="stElementContainer"]:has(.nc-sheet-backdrop) {
    position: absolute !important;
    inset: 0 !important;
    width: 100% !important;
    height: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    z-index: 15 !important;
    pointer-events: auto !important;
  }

  .nc-sheet-backdrop {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    background: rgba(15, 23, 42, 0.48);
    backdrop-filter: blur(5px);
    -webkit-backdrop-filter: blur(5px);
  }

  [data-testid="stLayoutWrapper"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) {
    position: absolute !important;
    left: 0 !important;
    right: 0 !important;
    bottom: 0 !important;
    width: 100% !important;
    max-width: 100% !important;
    max-height: 85% !important;
    overflow-y: auto !important;
    margin: 0 !important;
    padding: 0.55rem 1.25rem 1.65rem 1.25rem !important;
    background: #FFFFFF !important;
    border-top-left-radius: 26px !important;
    border-top-right-radius: 26px !important;
    box-shadow: 0 -10px 32px rgba(15, 23, 42, 0.25) !important;
    z-index: 25 !important;
    animation: ncSheetSlideUp 200ms cubic-bezier(0.2, 0, 0, 1) !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) {
    gap: 8px !important;
    position: relative !important;
    flex: 0 0 auto !important;
    min-height: 0 !important;
    height: auto !important;
  }

  [data-testid="stLayoutWrapper"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) [data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
  }

  [data-testid="stLayoutWrapper"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) [data-testid="stHorizontalBlock"]:has(.st-key-close_sheet_btn) {
    align-items: flex-start !important;
  }

  .st-key-sheet_helpful_skip button {
    border: none !important;
    background: transparent !important;
    color: #434655 !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    min-height: 34px !important;
    padding: 4px 8px !important;
  }

  .st-key-sheet_helpful_skip button:hover {
    color: #630ED4 !important;
    background: #F3F2FE !important;
  }

  .nc-sheet-handle {
    width: 38px;
    height: 4px;
    border-radius: 999px;
    background: #D4D5E2;
    margin: 0.05rem auto 0.35rem auto;
  }

  .nc-sheet-header {
    margin-bottom: 8px;
  }

  .nc-sheet-eyebrow {
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    color: #630ED4;
    margin-bottom: 0.18rem;
  }

  .nc-sheet-question {
    font-size: 0.98rem;
    font-weight: 600;
    line-height: 1.35;
    color: #1A1B23;
  }

  .st-key-close_sheet_btn {
    display: flex !important;
    justify-content: flex-end !important;
  }

  .st-key-close_sheet_btn button {
    width: 32px !important;
    min-width: 32px !important;
    height: 32px !important;
    min-height: 32px !important;
    border-radius: 9999px !important;
    padding: 0 !important;
    font-size: 0.85rem !important;
    background: #F3F2FE !important;
    border: 1px solid #E2E1ED !important;
    color: #434655 !important;
    box-shadow: none !important;
  }

  .st-key-close_sheet_btn button:hover {
    background: #E0E1F4 !important;
    color: #1A1B23 !important;
  }

  [data-testid="stLayoutWrapper"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) [class*="st-key-sound_opt_"] button {
    min-height: 42px !important;
    padding: 0.4rem 0.75rem !important;
    border-radius: 12px !important;
    border: 1px solid #C4C5D7 !important;
    background: #FFFFFF !important;
    color: #1A1B23 !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
  }

  [data-testid="stLayoutWrapper"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) [class*="st-key-sound_opt_"] button:hover {
    border-color: #630ED4 !important;
    background: #F3F2FE !important;
    color: #630ED4 !important;
  }

  @media (max-width: 539px) {
    [data-testid="stElementContainer"]:has(.nc-sheet-backdrop) {
      position: fixed !important;
      inset: 0 !important;
    }
    .nc-sheet-backdrop {
      position: fixed;
      inset: 0;
    }
    [data-testid="stLayoutWrapper"]:has(.nc-sheet-scope):not(:has(.nc-hero-scope)):not(:has(.nc-topbar-scope)) {
      position: fixed !important;
      left: 0 !important;
      right: 0 !important;
      bottom: 0 !important;
      max-height: 84vh !important;
      padding-bottom: 1.5rem !important;
    }
  }

  /* Dedicated Morphing-Appliance Loading Screen */
  @keyframes ncApplianceMorph {
    0% {
      opacity: 0;
      transform: scale(0.58) rotate(-14deg);
      filter: blur(6px);
    }
    6% {
      opacity: 1;
      transform: scale(1.06) rotate(2deg);
      filter: blur(0px);
    }
    12%, 23% {
      opacity: 1;
      transform: scale(1) rotate(0deg);
      filter: blur(0px);
    }
    29% {
      opacity: 0;
      transform: scale(1.16) rotate(14deg);
      filter: blur(6px);
    }
    100% {
      opacity: 0;
      transform: scale(0.58) rotate(-14deg);
      filter: blur(6px);
    }
  }

  [data-testid="stMainBlockContainer"]:has(.nc-loading-screen) > div,
  .block-container:has(.nc-loading-screen) > div {
    overflow: hidden !important;
    position: static !important;
  }

  [data-testid="stMainBlockContainer"]:has(.nc-loading-screen) > div > *,
  .block-container:has(.nc-loading-screen) > div > *,
  [data-testid="stMainBlockContainer"]:has(.nc-loading-screen) [data-testid="stLayoutWrapper"],
  [data-testid="stMainBlockContainer"]:has(.nc-loading-screen) [data-testid="stVerticalBlock"] {
    position: static !important;
    border: none !important;
    background: transparent !important;
  }

  [data-testid="stElementContainer"]:has(.nc-loading-screen) {
    position: absolute !important;
    inset: 0 !important;
    width: 100% !important;
    height: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    z-index: 30 !important;
    background: #FFFFFF !important;
  }

  .nc-loading-screen {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    background: #FFFFFF;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 32px 28px;
    text-align: center;
    gap: 12px;
  }

  .nc-morph-stage {
    position: relative;
    width: 96px;
    height: 96px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0 auto;
  }

  .nc-appliance {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    opacity: 0;
    animation: ncApplianceMorph 4.8s cubic-bezier(0.22, 1, 0.36, 1) infinite;
    will-change: transform, opacity, filter;
  }

  .nc-appliance-1 {
    animation-delay: 0s;
  }

  .nc-appliance-2 {
    animation-delay: -3.6s;
  }

  .nc-appliance-3 {
    animation-delay: -2.4s;
  }

  .nc-appliance-4 {
    animation-delay: -1.2s;
  }

  .nc-loading-title {
    font-size: 1.08rem;
    font-weight: 700;
    line-height: 1.38;
    color: #1A1B23;
    max-width: 268px;
    margin: 0 auto;
    text-align: center;
  }

  @media (max-width: 539px) {
    [data-testid="stElementContainer"]:has(.nc-loading-screen),
    .nc-loading-screen {
      position: fixed !important;
      inset: 0 !important;
      width: 100vw !important;
      height: 100dvh !important;
    }
  }
</style>
"""


def inject_styles() -> None:
    """Apply phone-frame and Material-violet Need Card styles."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

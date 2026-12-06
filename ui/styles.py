"""Mobile-first CSS with a phone-frame container on desktop and accessible verdict metadata."""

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
        bg="#EFF6FF",
        border="#3B82F6",
        text="#1E40AF",
    ),
    Verdict.URGENT_PROFESSIONAL: VerdictBadge(
        icon="🚨",
        label="Urgent: stop use & call a pro",
        bg="#FEF2F2",
        border="#EF4444",
        text="#991B1B",
    ),
}

URGENCY_LABELS: dict[Urgency, str] = {
    Urgency.NOW: "Urgency: Now",
    Urgency.SOON: "Urgency: Soon",
    Urgency.CAN_WAIT: "Urgency: Can wait",
}

GLOBAL_CSS = """
<style>
  #MainMenu, footer, header[data-testid="stHeader"] {
    visibility: hidden;
    height: 0;
  }

  /* Plain white backdrop outside the phone frame on desktop */
  html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
    background: #FFFFFF !important;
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
    background: #F8FAFC !important;
    border: 11px solid #0F172A !important;
    border-radius: 44px !important;
    box-shadow: none !important;
    padding: 46px 0 28px 0 !important;
    overflow: hidden !important;
    transform: scale(0.95) !important;
    transform-origin: center center !important;
  }

  /* Scrollable inner phone viewport between Dynamic Island and Home Indicator */
  [data-testid="stMainBlockContainer"] > div,
  .block-container > div {
    flex: 1 1 auto !important;
    min-height: 0 !important;
    height: 100% !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    padding: 0.35rem 0.95rem 1.25rem 0.95rem !important;
    scrollbar-width: thin;
  }

  /* Phone speaker / Dynamic Island pill */
  .block-container::before {
    content: "";
    position: absolute;
    top: 12px;
    left: 50%;
    transform: translateX(-50%);
    width: 108px;
    height: 24px;
    background: #0F172A;
    border-radius: 999px;
    z-index: 10;
  }

  /* Phone home gesture bar */
  .block-container::after {
    content: "";
    position: absolute;
    bottom: 10px;
    left: 50%;
    transform: translateX(-50%);
    width: 118px;
    height: 4px;
    background: #94A3B8;
    border-radius: 999px;
    opacity: 0.7;
  }

  /* Edge-to-edge native fit on actual phones */
  @media (max-width: 539px) {
    [data-testid="stAppViewContainer"],
    [data-testid="stApp"] {
      background: #F8FAFC !important;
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
      padding: 1.1rem 0.9rem 2.2rem 0.9rem !important;
      overflow: visible !important;
      transform: none !important;
    }
    [data-testid="stMainBlockContainer"] > div,
    .block-container > div {
      height: auto !important;
      overflow: visible !important;
      padding: 0 !important;
    }
    .block-container::before,
    .block-container::after {
      display: none !important;
    }
  }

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
  }

  .stButton > button p, .stDownloadButton > button p {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
  }

  .nc-statusbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.74rem;
    font-weight: 700;
    color: #475569;
    margin-bottom: 0.65rem;
    padding: 0 0.15rem;
  }

  .nc-appbar {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 16px;
    padding: 0.85rem 0.95rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  }

  .nc-header-title {
    font-size: 1.45rem;
    font-weight: 800;
    color: #0F172A;
    margin: 0 0 0.2rem 0;
    line-height: 1.2;
  }

  .nc-header-sub {
    font-size: 0.88rem;
    color: #475569;
    margin: 0;
    line-height: 1.38;
  }

  .nc-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 16px;
    padding: 1rem 1.05rem;
    margin-top: 0.85rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  }

  .nc-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.72rem;
    border-radius: 999px;
    font-size: 0.86rem;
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
    background: #F1F5F9;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 999px;
    padding: 0.16rem 0.55rem;
    font-size: 0.76rem;
    font-weight: 600;
  }

  .nc-summary {
    font-size: 0.98rem;
    font-weight: 600;
    color: #0F172A;
    line-height: 1.42;
    margin: 0.15rem 0 0 0;
  }

  .nc-safety {
    background: #FEF2F2;
    border-left: 4px solid #DC2626;
    color: #7F1D1D;
    padding: 0.7rem 0.85rem;
    border-radius: 8px;
    margin-top: 0.8rem;
    font-size: 0.88rem;
    line-height: 1.42;
  }

  .nc-section-title {
    font-size: 0.8rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569;
    font-weight: 700;
    margin: 0.95rem 0 0.35rem 0;
  }

  .nc-brief-box {
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 0.75rem 0.85rem;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.82rem;
    color: #0F172A;
    white-space: pre-wrap;
    line-height: 1.48;
  }

  .nc-confidence {
    margin-top: 0.9rem;
    padding-top: 0.7rem;
    border-top: 1px solid #E2E8F0;
    font-size: 0.82rem;
    color: #475569;
  }

  .nc-footer {
    margin-top: 1.6rem;
    padding-top: 0.85rem;
    border-top: 1px solid #E2E8F0;
    font-size: 0.76rem;
    color: #64748B;
    text-align: center;
    line-height: 1.45;
  }
</style>
"""


def inject_styles() -> None:
    """Apply phone-frame and mobile-first Need Card styles."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

"""Mobile-first CSS and accessible verdict metadata for Need Card."""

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

  .block-container {
    max-width: 680px !important;
    padding-top: 1.5rem !important;
    padding-bottom: 3rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
  }

  .stButton > button, .stDownloadButton > button {
    min-height: 44px;
    border-radius: 10px;
    font-weight: 600;
  }

  .nc-header-title {
    font-size: 1.85rem;
    font-weight: 800;
    color: #0F172A;
    margin: 0 0 0.25rem 0;
    line-height: 1.2;
  }

  .nc-header-sub {
    font-size: 0.98rem;
    color: #475569;
    margin: 0 0 1.25rem 0;
  }

  .nc-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 1.15rem 1.2rem;
    margin-top: 1rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  }

  .nc-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.35rem 0.75rem;
    border-radius: 999px;
    font-size: 0.92rem;
    font-weight: 700;
    margin-bottom: 0.65rem;
  }

  .nc-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin-bottom: 0.75rem;
  }

  .nc-chip {
    background: #F1F5F9;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 999px;
    padding: 0.18rem 0.6rem;
    font-size: 0.8rem;
    font-weight: 600;
  }

  .nc-summary {
    font-size: 1.06rem;
    font-weight: 600;
    color: #0F172A;
    line-height: 1.45;
    margin: 0.2rem 0 0 0;
  }

  .nc-safety {
    background: #FEF2F2;
    border-left: 4px solid #DC2626;
    color: #7F1D1D;
    padding: 0.75rem 0.9rem;
    border-radius: 8px;
    margin-top: 0.85rem;
    font-size: 0.94rem;
    line-height: 1.45;
  }

  .nc-section-title {
    font-size: 0.88rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569;
    font-weight: 700;
    margin: 1rem 0 0.4rem 0;
  }

  .nc-brief-box {
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 0.8rem 0.9rem;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.86rem;
    color: #0F172A;
    white-space: pre-wrap;
    line-height: 1.5;
  }

  .nc-confidence {
    margin-top: 1rem;
    padding-top: 0.75rem;
    border-top: 1px solid #E2E8F0;
    font-size: 0.86rem;
    color: #475569;
  }

  .nc-footer {
    margin-top: 2.25rem;
    padding-top: 1rem;
    border-top: 1px solid #E2E8F0;
    font-size: 0.82rem;
    color: #64748B;
    text-align: center;
    line-height: 1.5;
  }
</style>
"""


def inject_styles() -> None:
    """Apply mobile-first Need Card styles."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

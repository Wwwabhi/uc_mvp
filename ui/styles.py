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
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Nunito+Sans:opsz,wght@6..12,400;6..12,500;6..12,600;6..12,700;6..12,800&display=swap');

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
      padding-top: 0.85rem !important;
      padding-left: 1.1rem !important;
      padding-right: 1.1rem !important;
    }
    [data-testid="stLayoutWrapper"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])),
    [data-testid="stLayoutWrapper"]:has(.nc-topbar-scope):not(:has(.nc-footer)) {
      width: calc(100% + 1.8rem) !important;
      margin-left: -0.9rem !important;
      margin-right: -0.9rem !important;
    }
    [data-testid="stHorizontalBlock"]:has(.st-key-chip_0) {
      width: calc(100% + 1.8rem) !important;
      margin-left: -0.9rem !important;
      margin-right: -0.9rem !important;
      padding-left: 0.9rem !important;
      padding-right: 0.9rem !important;
    }
    [data-testid="stAppViewContainer"]:has(.nc-result-scope),
    [data-testid="stApp"]:has(.nc-result-scope) {
      background: #F4F4F7 !important;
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
  [data-testid="stElementContainer"]:has(.nc-block-card),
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
    background: #F9F9FB !important;
    max-width: none !important;
    width: 100% !important;
    min-height: 236px !important;
    margin: 0 !important;
    padding: 2.75rem 1.25rem 1.35rem 1.25rem !important;
    border-bottom: none !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) [data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 8px !important;
    width: 100% !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child,
  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child,
  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child,
  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {
    flex: 0 0 42px !important;
    width: 42px !important;
    min-width: 42px !important;
    max-width: 42px !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-hero-scope):not(:has([data-testid="stForm"])) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(2),
  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(2) {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
  }

  /* Compact help alert so toggling Help fits inside the phone frame without scrolling */
  [data-testid="stMainBlockContainer"] [data-testid="stAlert"] {
    padding: 0.48rem 0.75rem !important;
    border-radius: 12px !important;
    margin: 0 !important;
  }

  [data-testid="stMainBlockContainer"] [data-testid="stAlert"] p,
  [data-testid="stMainBlockContainer"] [data-testid="stAlert"] li {
    font-size: 0.75rem !important;
    line-height: 1.3 !important;
    margin-bottom: 2px !important;
  }

  [data-testid="stMainBlockContainer"] [data-testid="stAlert"] ul {
    margin: 2px 0 0 0 !important;
    padding-left: 1rem !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):not(:has(.nc-footer)) {
    background: #FFFFFF !important;
    max-width: none !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 2.75rem 1.25rem 0.75rem 1.25rem !important;
    border-bottom: 1px solid #E8E8F0 !important;
  }

  /* Result page uses soft grey backdrop while each information block is its own white card */
  [data-testid="stMainBlockContainer"]:has(.nc-result-scope),
  .block-container:has(.nc-result-scope),
  [data-testid="stMainBlockContainer"]:has(.nc-result-scope) > div,
  .block-container:has(.nc-result-scope) > div {
    background: #F4F4F7 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-topbar-scope):has(.nc-result-scope) {
    gap: 14px !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-block-card):not(:has(.nc-topbar-scope)):not(:has(.nc-footer)) {
    background: #FFFFFF !important;
    border: 1px solid #E8E8F0 !important;
    border-radius: 16px !important;
    padding: 16px !important;
    gap: 8px !important;
    margin: 0 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-block-card):not(:has(.nc-topbar-scope)):not(:has(.nc-footer)) [data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-block-card):not(:has(.nc-topbar-scope)):not(:has(.nc-footer)) .nc-section-title,
  [data-testid="stVerticalBlock"]:has(.nc-block-card):not(:has(.nc-topbar-scope)):not(:has(.nc-footer)) .nc-section-title--spaced {
    margin-top: 0 !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-result-scope) [data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #E8E8F0 !important;
    border-radius: 16px !important;
    overflow: hidden !important;
  }

  [data-testid="stVerticalBlock"]:has(.nc-block-card):not(:has(.nc-topbar-scope)):not(:has(.nc-footer)) [data-testid="stExpander"] {
    background: #F8F8FA !important;
    border: 1px solid #E2E1ED !important;
    border-radius: 12px !important;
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
    width: 40px !important;
    min-width: 40px !important;
    height: 40px !important;
    min-height: 40px !important;
    border-radius: 9999px !important;
    padding: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 0 !important;
    font-size: 1.15rem !important;
    background: transparent !important;
    border: none !important;
    color: #1A1B23 !important;
    box-shadow: none !important;
  }

  .st-key-back_btn button:hover,
  .st-key-result_back_btn button:hover {
    background: #F3F2FE !important;
  }

  .st-key-help_btn {
    display: flex !important;
    justify-content: flex-end !important;
  }

  .st-key-help_btn button {
    width: 40px !important;
    min-width: 40px !important;
    height: 40px !important;
    min-height: 40px !important;
    border-radius: 9999px !important;
    padding: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 0 !important;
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

  .st-key-back_btn [data-testid="stIconMaterial"],
  .st-key-result_back_btn [data-testid="stIconMaterial"] {
    font-size: 22px !important;
    line-height: 1 !important;
    color: #1A1B23 !important;
  }

  .st-key-help_btn [data-testid="stIconMaterial"] {
    font-size: 20px !important;
    line-height: 1 !important;
    color: #434655 !important;
  }

  .nc-hero-grid {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding-top: 0.75rem;
  }

  .nc-hero-copy {
    flex: 1;
    min-width: 0;
  }

  .nc-hero-wrap h1.nc-hero-title,
  h1.nc-hero-title {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 32px !important;
    font-weight: 700 !important;
    line-height: 38px !important;
    letter-spacing: -0.4px !important;
    color: #630ED4 !important;
    margin: 0 0 8px 0 !important;
    padding: 0 !important;
  }

  .nc-hero-sub {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 14px;
    font-weight: 400;
    line-height: 20px;
    color: #434655;
    margin: 0;
  }

  .nc-hero-art {
    width: 118px;
    height: 118px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  /* Horizontal scrollable example cards strictly scoped by widget keys */
  [data-testid="stLayoutWrapper"]:has(.st-key-chip_0) {
    max-width: none !important;
    overflow: visible !important;
  }

  [data-testid="stHorizontalBlock"]:has(.st-key-chip_0) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: stretch !important;
    justify-content: flex-start !important;
    overflow-x: auto !important;
    overflow-y: hidden !important;
    gap: 10px !important;
    width: calc(100% + 2.5rem) !important;
    max-width: none !important;
    margin-left: -1.25rem !important;
    margin-right: -1.25rem !important;
    padding: 2px 1.25rem 4px 1.25rem !important;
    scrollbar-width: none !important;
    -ms-overflow-style: none !important;
    -webkit-overflow-scrolling: touch !important;
  }

  [data-testid="stHorizontalBlock"]:has(.st-key-chip_0)::-webkit-scrollbar {
    display: none !important;
  }

  [data-testid="stHorizontalBlock"]:has(.st-key-chip_0) > [data-testid="stColumn"] {
    flex: 0 0 142px !important;
    width: 142px !important;
    min-width: 142px !important;
    max-width: 142px !important;
  }

  .st-key-chip_0 button,
  .st-key-chip_1 button,
  .st-key-chip_2 button {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    justify-content: flex-start !important;
    gap: 6px !important;
    text-align: left !important;
    width: 100% !important;
    height: 96px !important;
    min-height: 96px !important;
    padding: 12px 13px !important;
    border-radius: 16px !important;
    border: 1px solid #E2E1ED !important;
    background: linear-gradient(180deg, #FFFFFF 42%, #F4F3FC 100%) !important;
    color: #1A1B23 !important;
    box-shadow: 0 1px 2px rgba(26, 27, 35, 0.03) !important;
    transition: border-color 120ms ease-out, background 120ms ease-out, transform 120ms ease-out !important;
  }

  .st-key-chip_0 button::before,
  .st-key-chip_1 button::before,
  .st-key-chip_2 button::before {
    content: "";
    display: block;
    width: 20px;
    height: 20px;
    flex-shrink: 0;
    margin-bottom: 1px;
    background-repeat: no-repeat;
    background-position: center;
    background-size: contain;
  }

  .st-key-chip_0 button::before {
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23630ED4'%3E%3Cpath d='M22 11h-4.17l3.24-3.24-1.41-1.42L15 11h-2V9l4.66-4.66-1.42-1.41L13 6.17V2h-2v4.17L7.76 2.93 6.34 4.34 11 9v2H9L4.34 6.34 2.93 7.76 6.17 11H2v2h4.17l-3.24 3.24 1.41 1.42L9 13h2v2l-4.66 4.66 1.42 1.41L11 17.83V22h2v-4.17l3.24 3.24 1.42-1.41L13 15v-2h2l4.66 4.66 1.41-1.42L17.83 13H22z'/%3E%3C/svg%3E");
  }

  .st-key-chip_1 button::before {
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23630ED4' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z'/%3E%3C/svg%3E");
  }

  .st-key-chip_2 button::before {
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23630ED4'%3E%3Cpath d='M16 11h-1V3c0-1.1-.9-2-2-2h-2c-1.1 0-2 .9-2 2v8H8c-2.76 0-5 2.24-5 5v7h18v-7c0-2.76-2.24-5-5-5zm-5-8h2v8h-2V3zm8 18h-2v-3c0-.55-.45-1-1-1s-1 .45-1 1v3h-2v-3c0-.55-.45-1-1-1s-1 .45-1 1v3H9v-3c0-.55-.45-1-1-1s-1 .45-1 1v3H5v-5c0-1.65 1.35-3 3-3h8c1.65 0 3 1.35 3 3v5z'/%3E%3C/svg%3E");
  }

  .st-key-chip_0 button > div,
  .st-key-chip_1 button > div,
  .st-key-chip_2 button > div,
  .st-key-chip_0 button [data-testid="stMarkdownContainer"],
  .st-key-chip_1 button [data-testid="stMarkdownContainer"],
  .st-key-chip_2 button [data-testid="stMarkdownContainer"] {
    width: 100% !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: flex-start !important;
    text-align: left !important;
    margin: 0 !important;
    padding: 0 !important;
  }

  .st-key-chip_0 button p,
  .st-key-chip_1 button p,
  .st-key-chip_2 button p {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 14.5px !important;
    font-weight: 600 !important;
    line-height: 18px !important;
    color: #1A1B23 !important;
    margin: 0 !important;
    width: 100% !important;
    text-align: left !important;
  }

  .st-key-chip_0 button::after,
  .st-key-chip_1 button::after,
  .st-key-chip_2 button::after {
    display: inline-flex;
    align-items: center;
    margin-top: auto;
    padding-left: 17px;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 12px;
    font-weight: 400;
    line-height: 16px;
    color: #434655;
    background-repeat: no-repeat;
    background-position: left center;
    background-size: 13px 13px;
  }

  .st-key-chip_0 button::after {
    content: "4.5k resolved";
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23D97706'%3E%3Cpath d='M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z'/%3E%3C/svg%3E");
  }

  .st-key-chip_1 button::after {
    content: "2.3k resolved";
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23E11D48'%3E%3Cpath d='M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z'/%3E%3C/svg%3E");
  }

  .st-key-chip_2 button::after {
    content: "1.1k resolved";
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23E11D48'%3E%3Cpath d='M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z'/%3E%3C/svg%3E");
  }

  .st-key-chip_0 button:hover,
  .st-key-chip_1 button:hover,
  .st-key-chip_2 button:hover {
    border-color: #630ED4 !important;
    background: linear-gradient(180deg, #FFFFFF 30%, #EFEAFE 100%) !important;
    transform: translateY(-1px);
  }

  .st-key-chip_0 button:hover p,
  .st-key-chip_1 button:hover p,
  .st-key-chip_2 button:hover p {
    color: #630ED4 !important;
  }

  /* Clean borderless form wrapper matching docked bottom sheet look */
  [data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
  }

  [data-testid="stForm"]:has(textarea) [data-testid="stVerticalBlock"] {
    position: relative !important;
    gap: 0 !important;
  }

  [data-testid="stForm"]:has(textarea) [data-testid="InputInstructions"] {
    display: none !important;
  }

  /* Clean single-border textarea matching outline-variant #C4C5D7 & 16px radius */
  [data-testid="stTextArea"] > div,
  [data-testid="stTextArea"] div,
  [data-testid="stTextAreaRootElement"],
  [data-testid="stTextArea"] [data-baseweb="textarea"],
  [data-testid="stTextArea"] [data-baseweb="base-input"] {
    border: none !important;
    border-width: 0 !important;
    border-style: none !important;
    outline: none !important;
    background: transparent !important;
    box-shadow: none !important;
    border-radius: 16px !important;
  }

  [data-testid="stTextArea"] textarea {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    border-radius: 16px !important;
    border: 1px solid #C4C5D7 !important;
    background: #FFFFFF !important;
    color: #1A1B23 !important;
    font-size: 14px !important;
    line-height: 20px !important;
    padding: 0.85rem 3.1rem 0.85rem 1rem !important;
    resize: none !important;
  }

  [data-testid="stTextArea"] textarea::placeholder {
    color: #525565 !important;
    opacity: 1 !important;
  }

  [data-testid="stTextArea"] textarea:focus {
    border-color: #630ED4 !important;
    box-shadow: 0 0 0 1px #630ED4 !important;
  }

  /* Inline send icon tucked inside bottom-right of textarea (no separate bottom CTA) */
  [data-testid="stForm"]:has(textarea) [data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]) {
    position: absolute !important;
    right: 10px !important;
    bottom: 10px !important;
    width: 32px !important;
    height: 32px !important;
    margin: 0 !important;
    z-index: 5 !important;
  }

  [data-testid="stForm"]:has(textarea) [data-testid="stFormSubmitButton"] {
    display: flex !important;
    justify-content: flex-end !important;
  }

  [data-testid="stForm"]:has(textarea) [data-testid="stFormSubmitButton"] > button,
  [data-testid="stForm"]:has(textarea) [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
    width: 32px !important;
    min-width: 32px !important;
    height: 32px !important;
    min-height: 32px !important;
    padding: 0 !important;
    border: none !important;
    border-radius: 9999px !important;
    background: #630ED4 !important;
    color: #FFFFFF !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 0 !important;
    box-shadow: none !important;
  }

  [data-testid="stForm"]:has(textarea) [data-testid="stFormSubmitButton"] > button:hover {
    background: #4F0BA9 !important;
  }

  [data-testid="stForm"]:has(textarea) [data-testid="stFormSubmitButton"] [data-testid="stIconMaterial"] {
    font-size: 18px !important;
    line-height: 1 !important;
    color: #FFFFFF !important;
  }

  /* Primary dark charcoal CTA button for follow-up modal form */
  [data-testid="stForm"]:not(:has(textarea)) [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"],
  [data-testid="stForm"]:not(:has(textarea)) [data-testid="stFormSubmitButton"] > button {
    background: #2E3039 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 12px !important;
    min-height: 48px !important;
    font-size: 0.94rem !important;
    font-weight: 600 !important;
    box-shadow: none !important;
  }

  [data-testid="stForm"]:not(:has(textarea)) [data-testid="stFormSubmitButton"] > button:hover {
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
    background: #FFFFFF;
    border: 1px solid #E8E8F0;
    border-radius: 16px;
    padding: 16px;
    margin: 0;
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
    border: 1px solid #E8E8F0;
    border-radius: 16px;
    padding: 16px;
    margin: 0;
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
    background: #FFFFFF;
    border: 1px solid #E8E8F0;
    border-radius: 16px;
    padding: 14px 16px;
    margin: 0;
    font-size: 0.82rem;
    color: #434655;
  }

  .nc-footer {
    margin-top: 12px;
    padding-top: 12px;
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

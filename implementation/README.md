# Need Card MVP — Streamlit Implementation Plan & Senior Engineering Review

> **Status:** Implementation Blueprint (Adapted from Next.js/Vercel brief to **Python + Streamlit**)
> **Core Rule:** Independent prototype. Not affiliated with Urban Company. Never books, quotes prices, offers discounts, or recommends a service when a self-check or waiting is enough.

---

## 1. Stack Adaptation: Original Brief → Streamlit

The original build brief assumed **Next.js (App Router) + TypeScript + Vercel**. Because we are hosting on **Streamlit** (e.g. Streamlit Community Cloud), the architecture shifts from a decoupled React/API-route app to a stateful Python web application:

| Layer | Original Brief | Streamlit MVP Equivalent |
| --- | --- | --- |
| **Framework** | Next.js (App Router) + TypeScript | **Streamlit** (`streamlit>=1.40`) + Python 3.11+ |
| **Hosting** | Vercel (public URL, no login) | **Streamlit Community Cloud** (public app, no auth) |
| **LLM & Tool Use** | Anthropic TypeScript SDK (`claude-sonnet-5-5` env var) | **Anthropic Python SDK** (`anthropic`) with `ANTHROPIC_MODEL` env/secret |
| **Schema Validation** | TypeScript + Zod/JSON Schema | **Pydantic v2** (`pydantic>=2.7`) generating Anthropic tool input schemas |
| **Calendar Export** | Client-side `.ics` generation | Python RFC-5545 `.ics` builder + `st.download_button` |
| **Home Job Log** | Browser `localStorage` (`try/catch` + reset) | `streamlit-js-eval` / custom `localStorage` bridge + `st.session_state` fallback (see Phase 5) |
| **Rate Limiting** | Next.js API route + Upstash Redis / memory | Global daily cap (`st.cache_resource` or Upstash REST) + per-session limit + optional `st.context.headers` IP hash |
| **Secrets** | Vercel Environment Variables | `.streamlit/secrets.toml` locally & Streamlit Cloud **Secrets** UI (never committed) |

---

## 2. Senior Developer Review: Recommended Changes & Polish

Before writing code, a senior engineer would flag **8 high-leverage gaps and Streamlit-specific pitfalls** in the original brief and fix them upfront:

### A. Architectural & Streamlit-Specific Fixes

1. **Unify the Tool-Calling Execution Loop (Critical Spec Bug Fix)**
   - *Gap in brief:* Section 4 says "The model must return these fields through a tool call", while Section 5 lists 5 separate tools (`triage_need`, `build_provider_brief`, `quote_checklist`, `log_service`, `export_calendar`). If the model only calls `triage_need` or splits across 3 tool calls in one turn, you either get partial card data or trigger extra round-trips (higher latency and cost).
   - *Senior fix:* Use a **two-tier tool architecture**:
     - **Server-side / Synthesis Tool (`render_need_card`)** OR **Multi-tool single-turn parallel tool use** where `triage_need` produces the core Need Card fields (`need_summary`, `category`, `urgency`, `verdict`, `first_checks`, `safety_note`, `confidence`, `follow_up_question`), while `build_provider_brief` and `quote_checklist` are invoked in the **same model turn** (Anthropic supports parallel tool calls) when applicable, and `log_service` / `export_calendar` act as intent signals that reveal the client-side UI actions.
     - *Even cleaner:* Enforce a deterministic merger in Python so the UI always receives one validated `NeedCardResponse` object, regardless of whether 1, 2, or 3 tools were emitted in that turn.

2. **`localStorage` in Streamlit Is Not Native**
   - *Gap in brief:* Streamlit runs Python on the server and communicates over a WebSocket. Standard Python code cannot read/write browser `localStorage` directly, and `st.session_state` resets when the user refreshes the tab.
   - *Senior fix:* Use a lightweight browser storage bridge (e.g., `streamlit-local-storage` or a tiny `st.components.v1.html` postMessage bridge) wrapped in error handling, **plus** keep an in-memory `st.session_state.home_log` mirror so private/incognito browsers with strict third-party storage rules still work during the session without crashing.

3. **Copy-to-Clipboard UX in Streamlit**
   - *Gap in brief:* Streamlit's `st.code(..., language=None)` has a tiny hover copy icon, which mobile users frequently miss!
   - *Senior fix:* Render the `provider_brief` in a clean bordered card AND provide a prominent, thumb-friendly **"Copy summary for provider"** button using a small HTML/JS clipboard component (`navigator.clipboard.writeText`) with clear `"Copied!"` visual feedback (plus a `st.code` fallback if clipboard permissions are blocked).

4. **Rate Limiting Without a Traditional Reverse Proxy**
   - *Gap in brief:* On Streamlit Community Cloud, requests share a container process over WebSockets. Relying solely on `X-Forwarded-For` can be inconsistent across websocket reconnects.
   - *Senior fix:* Implement a **3-layer defense**:
     1. Per-session cooldown & max requests (`st.session_state`: e.g., max 15 requests/session, 3-second debounce).
     2. Global process-level sliding-window + daily spend/request counter (`@st.cache_resource` thread-safe counter) to protect your API key from viral traffic spikes.
     3. Optional Upstash Redis REST check keyed on `SHA-256(IP + salt)` via `st.context.headers` (never storing raw IPs or user prompts).

5. **Streamlit Rerun Flicker & Double-Submit Protection**
   - *Pitfall:* Clicking an example chip or pressing Submit triggers a full script rerun. Double-tapping Submit on mobile can fire two API calls.
   - *Senior fix:* Use `st.session_state.is_loading` lock + `st.form` (or disabled buttons while `in_flight`), and handle example chips via `on_click` callbacks that populate the input state and trigger one clean single execution.

### B. Product & UX Polish Recommendations

6. **Deterministic Guardrail Layer (Never Trust the Prompt Alone)**
   - Add a fast Python post-processor on every model response *before* rendering:
     - **Safety failsafe:** If input triggers high-risk keywords (e.g., `"gas smell"`, `"sparking"`, `"burning smell"`, `"exposed wire"`) AND the model somehow returned non-urgent or DIY steps, override/flag or trigger retry, and strip `first_checks` when `verdict == "urgent_professional"`.
     - **Policy scrubber:** Scan output text for currency symbols/price claims (`₹`, `$`, `Rs.`, `INR`, `% off`, `discount`, `coupon`, `Urban Company policy`, `I have booked`). If caught, fail validation and trigger the 1-retry mechanism or safe fallback.
     - **Smart-quote normalizer:** Automatically convert curly quotes (`’`, `“`, `”`) to standard ASCII apostrophes/quotes (`'`, `"`) per Section 8.

7. **Clear "Single Follow-Up Question" State Machine**
   - *Gap in brief:* Section 3 step 3 says *"If the description is too vague, the agent asks one short follow-up question. Never more than one."* Without explicit state tracking, users could loop endlessly or lose their original input.
   - *Senior fix:* Model the conversation as a strict 2-step state machine:
     - `turn == 0`: Initial user input. Model may set `follow_up_question` (and optionally a partial/low-confidence card or hold the full card until answered).
     - `turn == 1`: User answers the follow-up. Prompt is sent as `Original issue + Follow-up Q&A` with `allow_follow_up=False` enforced in schema/prompt. Model **must** deliver the final Need Card.

8. **Hide Streamlit Chrome for a Consumer-Grade Feel**
   - Default Streamlit shows the top-right "Deploy" button, hamburger menu, and `"Made with Streamlit"` footer, which undermines trust and mobile ergonomics.
   - Inject clean CSS to hide `#MainMenu`, `header[data-testid="stHeader"]`, and default footer, constrain max width (`680px`) for crisp mobile/desktop readability, and render the mandatory independent prototype disclaimer cleanly at the bottom.

---

## 3. Target Project Structure

```text
uc_mvp/
├── app.py                          # Main Streamlit entry point (UI + state machine)
├── requirements.txt                # Pinned Python dependencies
├── .python-version                 # e.g. 3.11
├── .gitignore                      # Excludes .streamlit/secrets.toml, .env, __pycache__
├── .streamlit/
│   ├── config.toml                 # Theme, mobile layout, server settings
│   └── secrets.toml.example        # Template for ANTHROPIC_API_KEY, etc.
├── src/
│   ├── __init__.py
│   ├── schemas.py                  # Pydantic models + Anthropic tool definitions
│   ├── prompts/
│   │   ├── __init__.py
│   │   └── v1.py                   # Versioned system prompt (PROMPT_VERSION = "v1.0")
│   ├── llm_client.py               # Anthropic wrapper, retry logic, timeout, max_tokens
│   ├── guardrails.py               # Post-generation safety, price/policy & ASCII checks
│   ├── rate_limit.py               # Session + daily global cap + optional Upstash Redis
│   ├── calendar_export.py          # Pure Python RFC-5545 .ics generator
│   └── storage.py                  # Home log schema + localStorage/session bridge
├── ui/
│   ├── __init__.py
│   ├── styles.py                   # Mobile-first CSS & accessible verdict styling
│   └── components.py               # Need Card, Copy Button, Follow-up, Log, Footer
└── evals/
    ├── cases.csv                   # Human-authored expected labels (tool, verdict, bucket)
    ├── run_evals.py                # Automated eval runner (tool, over-nudge, safety, format)
    └── results.md                  # Versioned scorecards (v1.0 vs v1.1, etc.)
```

---

## 4. Implementation Phases

Execute in exact numerical order:

| Phase | Document | Focus |
| --- | --- | --- |
| **Phase 0** | [phase-0-setup-and-deploy.md](./phase-0-setup-and-deploy.md) | Repo setup, `.streamlit/config.toml`, secrets, early Streamlit Cloud deploy |
| **Phase 1** | [phase-1-schemas-and-tools.md](./phase-1-schemas-and-tools.md) | Need Card Pydantic schema, 5 tool specs, strict validation rules |
| **Phase 2** | [phase-2-system-prompt-and-llm-engine.md](./phase-2-system-prompt-and-llm-engine.md) | Versioned system prompt, Anthropic tool-use loop, 1-retry, guardrails |
| **Phase 3** | [phase-3-rate-limiting-and-security.md](./phase-3-rate-limiting-and-security.md) | Rate limits, daily spend cap, no-PII-storage guarantees, secret hygiene |
| **Phase 4** | [phase-4-streamlit-ui-and-ux.md](./phase-4-streamlit-ui-and-ux.md) | Mobile-first UI, chips, 1-follow-up flow, accessible Need Card, copy button |
| **Phase 5** | [phase-5-home-log-and-calendar.md](./phase-5-home-log-and-calendar.md) | Browser `localStorage` home log (with reset) + `.ics` calendar download |
| **Phase 6** | [phase-6-evals-and-hardening.md](./phase-6-evals-and-hardening.md) | Evals (`cases.csv`, tool choice, over-nudge <=10%, safety 100%, format) |
| **Phase 7** | [phase-7-launch-and-user-testing.md](./phase-7-launch-and-user-testing.md) | Pre-launch checklist, 3 real-user tests, screenshot & final sign-off |

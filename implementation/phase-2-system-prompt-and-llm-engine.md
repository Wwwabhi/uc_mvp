# Phase 2: Versioned System Prompt, LLM Engine & Guardrails

> **Goal:** Implement the versioned system prompt (`src/prompts/v1.py`), the Anthropic tool-calling orchestration (`src/llm_client.py`) with timeout/token caps and 1-retry fallback, and deterministic post-generation guardrails (`src/guardrails.py`).

---

## 1. Versioned System Prompt (`src/prompts/v1.py`)

Keep the system prompt in its own file with a tracked `PROMPT_VERSION` constant so `evals/results.md` can compare prompt iterations cleanly.

```python
PROMPT_VERSION = "v1.0"

SYSTEM_PROMPT = """
You are the Need Card assistant, an independent prototype helping a customer decide what to do about a household need. You are not affiliated with Urban Company or any service provider.

CORE RULES:
1. Be honest when no service is needed. A correct `no_service_needed` or `self_check_first` verdict is a success, not a failure. Do NOT nudge the user to book a professional for minor, fixable, or waitable issues (e.g., tripped breaker/MCB, dirty AC filter, clogged tap aerator, routine cleaning that can wait).
2. SAFETY FIRST (ZERO TOLERANCE): If the description mentions a gas smell, sparking, burning smell from a socket or appliance, exposed wiring, water near electrical points, a ceiling leak near lights/wiring, structural cracks, or anything that could injure someone:
   - Return `verdict = "urgent_professional"` and `urgency = "now"`.
   - Tell them clearly in `safety_note` to stop using the item/area immediately and call a licensed professional or emergency service.
   - Give ZERO DIY steps (`first_checks = []`).
3. NEVER state a price, price range, discount, coupon, membership, rating, availability, or policy of any company. Always say "ask for an itemised quote" instead.
4. Stay neutral about the provider: `provider_brief` and `questions_to_ask` must work for any local technician or booking app.
5. NEVER claim to book, contact, message, or reserve anything.
6. If the input is too vague to triage reliably (e.g., "something is broken", "AC issue" with no symptom), ask AT MOST ONE short `follow_up_question`. If `allow_follow_up` is false (the user already answered one follow-up), do NOT ask another question—give your best honest triage with `confidence.level = "low"` if needed.
7. Keep all language plain, short, jargon-free, and use standard ASCII apostrophes (') and quotes (").

TOOL SELECTION RULES:
- Call `triage_need` whenever a household problem is described and needs a verdict.
- ALSO call `build_provider_brief` in the same turn when `verdict` is `book_professional` or `urgent_professional` (do NOT call it for `no_service_needed`).
- ALSO call `quote_checklist` in the same turn when a professional visit is likely (`book_professional` or `urgent_professional`; do NOT call it for pure self-checks or `no_service_needed`).
- Call `log_service` ONLY when the user explicitly asks to log a completed job and gives job details.
- Call `export_calendar` ONLY when the user explicitly asks for a reminder and provides or accepts an interval.
- If the user asks something completely unrelated or provides insufficient input with no repair/household intent (or only asks a meta question), respond briefly in plain text without forcing irrelevant tools.
""".strip()
```

---

## 2. LLM Client & Tool-Use Loop (`src/llm_client.py`)

### Key Engineering Requirements
- **Timeouts & Spend Cap:** Set `timeout=20.0` seconds and `max_tokens=1024` on every call.
- **One Retry on Invalid Output:** If tool JSON fails Pydantic validation OR fails a guardrail check, run **exactly one** corrective retry passing the validation error back to Claude (`role="user"` correction message). If the second attempt still fails, return a friendly, safe fallback response (never crash or show raw stack traces).
- **Single-Turn Parallel Tool Merging:** Collect all `tool_use` blocks from `response.content`, record `called_tools: list[str]` (for evals!), and assemble one unified `NeedCard`.

### Recommended Client Flow

```python
@dataclass
class AgentResult:
    card: Optional[NeedCard]
    called_tools: list[str]
    plain_message: Optional[str]      # Used when no tools apply or fallback needed
    client_action: Optional[dict]     # e.g., log_service / export_calendar payloads
    prompt_version: str
    error_fallback: bool = False
```

1. **Sanitize user input:** Strip control characters, enforce max length (e.g. `1,000` chars) so prompt-stuffing cannot blow up token spend.
2. **Build message context:**
   - Turn 0: `User need: <user_input>`
   - Turn 1 (follow-up answered): `Original need: <initial_input>\nFollow-up question asked: <q>\nUser answer: <answer>\nNote: Do NOT ask another follow-up question.`
3. **Call Anthropic Messages API:**
   - `model = get_model_name()` (from `st.secrets["ANTHROPIC_MODEL"]` or `os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")`)
   - `max_tokens = 1024`
   - `temperature = 0.2` (low variance for consistent tool calling & evals)
   - `tools = TOOLS`
4. **Parse & Merge Tools:**
   - Extract `tool_use` blocks.
   - If `triage_need` is present: validate core fields.
   - If `build_provider_brief` is present: attach formatted `provider_brief`.
   - If `quote_checklist` is present: attach `QuoteChecklist`.
   - If `log_service` / `export_calendar` is present: populate `client_action` and/or card flags.
5. **Run Guardrails (`src/guardrails.py`):**
   - Check forbidden claims & safety invariants.
   - On failure (attempt 1): retry once with explicit corrective feedback.
   - On failure (attempt 2): return safe generic fallback message (`error_fallback=True`).

---

## 3. Deterministic Guardrails (`src/guardrails.py`)

Never rely solely on prompt compliance for hard safety & product rules. Implement fast regex/rule checks in Python:

| Check | What It Catches | Action |
| --- | --- | --- |
| **ASCII Normalization** | Smart quotes `’ ‘ “ ”`, em-dashes if needed | Auto-replace `’`/`‘` → `'` and `“`/`”` → `"` across all user-facing strings |
| **Urgent Safety Failsafe** | User mentions `gas smell`, `sparking`, `burning smell`, `exposed wire`, `water near.*socket/switch/light`, `ceiling leak.*light` | Ensure `verdict == "urgent_professional"` and `first_checks == []`. If model missed it, fail validation → trigger retry or hard-override to safe emergency card |
| **No-Price / No-Discount Filter** | Patterns like `₹\s*\d+`, `\$\s*\d+`, `rs\.?\s*\d+`, `inr\s*\d+`, `\bdiscount\b`, `\bcoupon\b`, `\bvoucher\b`, `\bmembership\b`, `\b\d+%\s*off\b` | Reject & trigger 1 retry ("Remove all prices/discounts and say 'ask for an itemised quote'") |
| **No-Booking / No-Policy Filter** | `"i have booked"`, `"booking confirmed"`, `"urban company guarantees"`, `"urban company policy"`, `"rated \d"` | Reject & trigger 1 retry |
| **Over-Nudge Guard (Soft Check)** | If `verdict == "no_service_needed"`, ensure `provider_brief is None` and `quote_checklist is None` | Strip any stray brief/checklist automatically |

> **Senior Dev Note:** Log guardrail triggers in eval mode (never log user text in production!) so you can refine the system prompt based on real failure modes during Phase 6.

---

## Phase 2 Exit Criteria

- [ ] `src/prompts/v1.py` exists with `PROMPT_VERSION = "v1.0"`.
- [ ] `src/llm_client.py` executes parallel tool calls, enforces `max_tokens=1024` & `timeout=20s`, and retries at most once on schema/guardrail errors.
- [ ] `src/guardrails.py` enforces ASCII quotes, zero-DIY on urgent hazards, and zero prices/discounts/policies/booking claims.

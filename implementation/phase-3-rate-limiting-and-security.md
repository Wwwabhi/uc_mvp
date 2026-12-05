# Phase 3: Rate Limiting, Spend Control & Privacy

> **Goal:** Protect the public Streamlit app against abuse, bot traffic, and runaway API bills while upholding the strict privacy rule: **no user text is stored on the server beyond the request**.

---

## 1. The Streamlit Reality Check (Senior Dev Note)

In Next.js/Vercel, each HTTP `POST /api/triage` has clean access to request IP headers in stateless serverless functions. In **Streamlit**:
- Users connect over a persistent **WebSocket** session.
- `st.context.headers` provides HTTP headers from the initial handshake (`X-Forwarded-For`, `User-Agent`), which works on Streamlit Community Cloud, though multiple users behind shared mobile/office NATs can share an IP.
- All users sharing a Streamlit container share Python module memory (`@st.cache_resource`).

Therefore, the most reliable architecture combines **Session Limits + Global Container Caps + Optional Upstash Redis**.

---

## 2. Three-Layer Rate Limiter (`src/rate_limit.py`)

### Layer 1: Per-Session Throttling (`st.session_state`)
- **Debounce:** Minimum `3 seconds` between LLM requests in the same browser session.
- **Session cap:** Max `15` LLM requests per session (prevents accidental loops or scripted browser abuse).
- **Duplicate query cache:** If the user submits the exact same text twice in the same session, return the cached `AgentResult` from `st.session_state` without hitting Anthropic again!

### Layer 2: Global Process Cap (`@st.cache_resource` + `threading.Lock`)
Protects your Anthropic account even if someone opens 100 incognito tabs:
- **Per-minute burst limit:** e.g. `20 requests / minute` globally across the instance.
- **Daily request cap:** e.g. `DAILY_REQUEST_CAP` (default `500/day`, configurable via `st.secrets`). Resets automatically at UTC midnight.

### Layer 3: Per-IP Window (Optional Upstash Redis REST or In-Memory Dict)
- Extract IP from `st.context.headers.get("X-Forwarded-For", "").split(",")[0].strip()` (fallback `"unknown"`).
- **Privacy rule:** Immediately hash the IP with a secret salt (`sha256(f"{ip}:{salt}")`) before storing in memory or sending to Upstash Redis. Never store raw IPs.
- Limit: e.g., `10 requests / hour` and `25 requests / day` per hashed IP.
- If `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` are set in `st.secrets`, call Upstash's REST `/pipeline` endpoint with `requests` (`timeout=1.5s`, fail-open to in-memory limiter if Redis times out so the app never breaks).

```python
class RateLimitDecision(BaseModel):
    allowed: bool
    reason: Optional[str] = None
    retry_after_seconds: Optional[int] = None
```

### Friendly Error UX on Rate Limit
When `allowed=False`, never raise an exception or show a red Python traceback. Show a calm card:
> *"We are getting a lot of requests right now (or you have reached the hourly limit). Please wait a minute and try again."*

---

## 3. Spend Control Checklist

1. **Anthropic Console Hard Limit (Human Step):**
   - Set a hard monthly spend limit (e.g. `$10`–`$25` for MVP testing) and low-balance email alerts on the dedicated API key.
2. **Per-Request Caps in Code:**
   - `max_tokens = 1024`
   - `timeout = 20.0` seconds
   - Input length cap: `1,000` characters (`st.text_area(..., max_chars=1000)`) + backend check.
3. **No Server-Side Logging of User Prompts:**
   - **Never** `print(user_input)`, `logging.info(user_input)`, or write `user_input` to any file, database, or Redis key.
   - Only log anonymous operational counters (`timestamp`, `status=ok|rate_limited|error`, `latency_ms`, `verdict`).

---

## Phase 3 Exit Criteria

- [ ] `src/rate_limit.py` enforces session cooldown, per-IP (hashed) limit, and global daily cap.
- [ ] Duplicate consecutive submissions in a session reuse cached results with 0 API calls.
- [ ] Zero user text is logged to stdout, stderr, files, or external stores.
- [ ] Anthropic API key has a hard monthly spend cap configured in the Anthropic Console.

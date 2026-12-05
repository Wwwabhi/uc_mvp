# Phase 4: Mobile-First Streamlit UI & UX Polish

> **Goal:** Build a fast, clean, single-page mobile-first Streamlit interface (`ui/styles.py`, `ui/components.py`, `app.py`) where a stranger can complete a task within **10 seconds of arriving**.

---

## 1. Visual Polish & Mobile-First CSS (`ui/styles.py`)

Default Streamlit styling has wide margins, visible developer menus, and oversized spacing on phones. Apply focused custom CSS:

- **Hide Streamlit developer chrome:** Hide `#MainMenu`, `header[data-testid="stHeader"]`, and default `footer` so the page feels like a real consumer product.
- **Readable mobile column:** Constrain `.block-container` to `max-width: 680px`, `padding: 1.25rem 1rem 3rem 1rem`.
- **Touch targets:** Minimum `44px` tap height on all buttons and example chips (`min-height: 44px`).
- **Accessible Verdict Badges (Never Color Alone):**
  Every verdict displays **both an icon and a clear human label** with high contrast (`>= 4.5:1`):

| Verdict Enum | Icon | Display Label | Badge Tone |
| --- | --- | --- | --- |
| `no_service_needed` | `✅` | **No service needed** | Soft green (`#ECFDF5` / `#065F46`) |
| `self_check_first` | `🔧` | **Try self-check first** | Soft amber (`#FFFBEB` / `#92400E`) |
| `book_professional` | `🧑‍🔧` | **Book a professional** | Soft blue (`#EFF6FF` / `#1E40AF`) |
| `urgent_professional` | `🚨` | **Urgent: stop use & call a pro** | Soft red (`#FEF2F2` / `#991B1B`) |

---

## 2. User Flow & State Machine (`app.py`)

### Session State Schema
```python
DEFAULT_STATE = {
    "user_input": "",
    "pending_followup": None,        # Holds {"original_input": str, "question": str}
    "current_result": None,          # AgentResult
    "is_loading": False,             # Double-submit lock
    "request_count": 0,
    "last_request_ts": 0.0,
    "last_query_cache": {},          # {normalized_prompt: AgentResult}
}
```

### Step-by-Step Screen Layout

1. **Header (Compact & Clear)**
   - Title: `Need Card`
   - 1-line subtitle: *"Describe what needs fixing at home. Get honest next steps before you book."*

2. **Input Area (Above the Fold)**
   - Text input / text area labelled: **"What needs fixing?"** (placeholder: *"e.g., My split AC is making a rattling noise and not cooling since yesterday"*).
   - **Three Example Chips** (horizontal row, wrapping cleanly on 360px phone screens):
     - `AC noise & not cooling` → populates `"My AC is making a noise and not cooling."`
     - `Leaking bathroom tap` → populates `"My bathroom tap keeps dripping even when turned off tightly."`
     - `Deep clean before guests` → populates `"Guests are arriving this weekend and the kitchen and two bathrooms need a deep clean."`
   - **Senior Dev UX Touch:** Clicking an example chip should **auto-submit immediately** (not just fill the box) so a stranger hits a working result in **1 tap (< 5 seconds)**.

3. **Single Follow-Up Question State (`turn == 1`)**
   - If the model returns `follow_up_question` and `pending_followup is None`:
     - Show a calm prompt card: *"One quick question to narrow this down:"* + the question.
     - Provide a small text input (`"Your answer..."`) + **"Get my Need Card"** button + **"Start over"** link.
     - **Strict invariant:** Never enter a second follow-up round. Pass `allow_follow_up=False` on turn 1.

4. **Loading & Error States**
   - Use `st.spinner("Checking what you need...")` (never leave the user staring at a frozen screen).
   - If rate-limited or API fails/times out: display a friendly `st.warning` or `st.info` card with a **"Try again"** button—never an unhandled exception or blank page.

---

## 3. Need Card Component (`ui/components.py`)

Render sections conditionally so the card stays crisp and never overwhelms the user:

1. **Card Header:**
   - Accessible Verdict Pill (`icon + label`)
   - Metadata chips: `Category` (e.g., `AC`) · `Urgency` (`Now` / `Soon` / `Can wait`)
   - `need_summary` in clear bold body text.

2. **Safety Alert (Shown ONLY when `safety_note` is present):**
   - High-contrast red/amber callout box at the top of the card body.
   - When `verdict == "urgent_professional"`, explicitly omit DIY steps.

3. **What to check first (`first_checks`):**
   - Shown only when `first_checks` is non-empty (up to 3 numbered plain-English steps).

4. **Provider Brief + Copy Button (`provider_brief`):**
   - Shown only when `provider_brief` is present (`book_professional`, `urgent_professional`, or escalated `self_check_first`).
   - Display inside a clean monospace/readable box.
   - **Thumb-friendly Copy Button:** Use a lightweight HTML/JS `st.components.v1.html(..., height=52)` button calling `navigator.clipboard.writeText(...)` that toggles text from `📋 Copy summary for provider` → `✓ Copied!` for 2 seconds.
   - *Fallback:* Also include a small `"Show plain text to select"` expander or `st.code` fallback in case an embedded browser blocks clipboard API.

5. **What a clear quote should include (`quote_checklist`):**
   - Shown only when `quote_checklist` is present.
   - Clean 6-item checklist inside an expanded card or `st.expander("What a clear quote should include", expanded=True)` covering: Visit charge, Labour, Parts, Warranty, Time estimate, If more work is found.

6. **Questions to ask any provider (`questions_to_ask`):**
   - Shown only when non-empty (up to 3 bulleted questions).

7. **Confidence Note (`confidence`):**
   - Subtle footer row inside the card: `Confidence: Medium — Would change if the outdoor fan isn't spinning.`

8. **Action Row (`Save to my home log` & `Add to calendar`):**
   - Shown **only when relevant** (details in Phase 5).

9. **Mandatory Page Footer (Always Visible):**
   ```text
   Independent prototype. Not affiliated with Urban Company. Not a substitute for a licensed professional.
   ```

---

## Phase 4 Exit Criteria

- [ ] Page renders cleanly at `375px` mobile width with zero horizontal scrolling.
- [ ] All 3 example chips work in 1 tap and produce complete Need Cards.
- [ ] Verdict always displays both an icon and a descriptive word label.
- [ ] Follow-up question triggers at most once per query.
- [ ] Copy button works on desktop and mobile browsers, and footer disclaimer is always visible.

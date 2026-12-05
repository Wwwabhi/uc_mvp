# Phase 5: Home Log (`localStorage`) & Calendar Export (`.ics`)

> **Goal:** Implement browser-side persistence for the Home Log (with `try/catch` & Reset) and client-downloadable `.ics` calendar reminders—completely free of server-side personal data storage.

---

## 1. Home Log Persistence (`src/storage.py`)

### Why Streamlit Needs Careful `localStorage` Handling (Senior Dev Note)
Streamlit executes Python on the server; `localStorage` lives in the user's browser.
- Using `streamlit-local-storage` (or a small custom JS component) introduces an asynchronous bridge on first render where the browser reports stored JSON back to Python.
- In private/incognito browsers or strict iOS Safari settings, `window.localStorage` can throw `SecurityError` or `QuotaExceededError`.

### Resilient Non-Blocking Pattern
1. **Avoid blocking `while` loops:** `streamlit-local-storage`'s default `LocalStorage()` constructor polls `while st.session_state[key] is None: time.sleep(0.1)`, which hangs if an iframe is blocked (incognito, ad-blocker, or `AppTest`). Call the underlying `_st_local_storage` CustomComponent directly without blocking loops, wrapped in `try/except`.
2. Store entries under a single namespaced key: `need_card_home_log_v1` (capped at `25` entries).
3. Keep an in-session mirror in `st.session_state.home_log` so even if `localStorage` is blocked by an iframe/browser policy, saving and viewing the log still works seamlessly for the active session.

### Log Entry Schema
```python
class HomeLogEntry(BaseModel):
    id: str                     # uuid4 short string
    saved_at: str               # ISO date e.g. "2026-12-06"
    category: Category
    summary: str                # Short job title / need_summary
    verdict: Verdict
    next_due_date: Optional[str] = None  # ISO date e.g. "2027-06-06"
```

### UI Rules (Section 8)
- Show **"Save to my home log"** button only when a Need Card is displayed (or when `log_service` tool was triggered) and this specific card hasn't already been saved.
- Clicking it saves the entry immediately and shows `"✓ Saved to your browser's home log (stored locally on this device)"`.
- Render a collapsible **"My home log (N)"** section below the card whenever `len(log) > 0`:
  - Lists saved jobs (date, category, summary, next due date if set).
  - Includes a **"Reset home log"** button (with inline confirmation or instant undo) that clears both `localStorage` and `st.session_state.home_log`.

---

## 2. Calendar Reminder Export (`src/calendar_export.py`)

### When to Show "Add to calendar"
Show the calendar reminder control **only when relevant**:
- When the category has a natural recurring maintenance cadence (e.g., `AC` service every 6 months, `pest control` every 3–6 months, `appliance` filter clean every 3 months, `cleaning` deep clean) OR when the user explicitly asked for a reminder (`export_calendar` tool called).
- Do **not** clutter an urgent emergency (`urgent_professional` for a sparking socket) or a one-off `no_service_needed` result with an unsolicited "Add to calendar" prompt unless the user asked for one.

### Interval Selector + Download Button
Provide sensible defaults while letting the user pick or accept an interval:
- Default interval suggestions by category (e.g., `AC` → `180 days`, `pest control` → `90 days`, `appliance` → `90 days`, `cleaning` → `90 days`, `other` → `180 days`), editable via a compact selectbox (`1 month`, `3 months`, `6 months`, `1 year`).
- Clicking **"Download calendar reminder (.ics)"** uses native `st.download_button`:
  - `mime="text/calendar"`
  - `file_name="need-card-reminder.ics"`

### RFC-5545 Compliant `.ics` Generator
Build the `.ics` string cleanly in pure Python (zero heavy dependencies):
- Include `VERSION:2.0`, `PRODID:-//Need Card MVP//EN`, `UID:<uuid>@needcard.local`, `DTSTAMP` in UTC (`YYYYMMDDTHHMMSSZ`), `DTSTART;VALUE=DATE:YYYYMMDD`, `DTEND;VALUE=DATE:YYYYMMDD` (+1 day all-day event), `SUMMARY` (escaped commas/semicolons/newlines), and `DESCRIPTION` reminding the user of what to check or brief (with zero prices/booking links).
- Use `\r\n` (CRLF) line endings per RFC 5545 so **Apple Calendar, Google Calendar, and Outlook** all import it cleanly on iOS, Android, and desktop.

---

## Phase 5 Exit Criteria

- [ ] Saving a job persists across page refresh in normal browsers and gracefully falls back to session state if `localStorage` is blocked.
- [ ] "Reset home log" wipes all saved entries cleanly.
- [ ] Downloaded `.ics` opens cleanly in Apple Calendar / Google Calendar on a phone.
- [ ] "Save to my home log" and "Add to calendar" appear only when relevant.

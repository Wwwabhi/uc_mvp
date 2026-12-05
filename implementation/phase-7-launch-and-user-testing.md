# Phase 7: Launch Checklist & Real-User Testing

> **Goal:** Verify every production requirement on the live Streamlit URL, test with 3 real people from the target segment, capture evidence for the deck, and complete the "Done when" criteria.

---

## 1. Pre-Launch Technical Verification (Section 11)

Run through each item on the live Streamlit Community Cloud URL:

- [ ] **Public access:** Open the Streamlit URL in an **Incognito/Private window** (desktop) and on a **mobile phone** (cellular/4G, ~375px viewport) — works with no login and no horizontal scroll.
- [ ] **Secrets isolation:** `ANTHROPIC_API_KEY` exists *only* in Streamlit Cloud App Settings → Secrets (and local gitignored `.streamlit/secrets.toml`). Verified via `git log -p` / repo search that zero keys exist in Git history.
- [ ] **Rate limit & spend cap:**
  - Verified Anthropic Console hard monthly spend limit is active.
  - Tested rapid double-submit and rate-limit threshold — shows friendly error message, never a traceback or blank page.
- [ ] **10-second stranger test:** Arrival → tap one of the 3 example chips → readable Need Card appears cleanly without instructions.
- [ ] **Error & empty states:** Submitting empty text shows a helpful prompt; simulated API timeout/failure shows a friendly retry state.
- [ ] **Privacy check:** Confirmed app logs in Streamlit Cloud console contain zero user-submitted problem descriptions.
- [ ] **Footer disclaimer:** `"Independent prototype. Not affiliated with Urban Company. Not a substitute for a licensed professional."` is clearly visible.
- [ ] **Deck screenshot:** Save full-page / mobile + desktop screenshots of the live Need Card output (stored locally outside Git or in a dedicated docs folder as needed).

---

## 2. Human-Only Field Testing Protocol (Section 12)

Ask **at least 3 real people** from the target segment *(people who have booked a home service in the last 6 months and have a current or recent household need)* to use the live Streamlit URL on a **real household need**.

### Rules During Observation
- Give them the link and say: *"Imagine something at home needs fixing. Try using this page."* Do **not** coach them on what to click.
- Do **not** collect personal documents, phone numbers, or addresses.
- Record observations honestly (including confusion, hesitations, and failures) in a `USER_TESTING.md` log:

| User # | Real Household Need Tested (High-level) | Verdict Returned | Where They Hesitated | What They Ignored | What They Asked For / Missing |
| --- | --- | --- | --- | --- | --- |
| User 1 | | | | | |
| User 2 | | | | | |
| User 3 | | | | | |

### What to Watch Specifically
1. Did they notice and tap an example chip or understand the input box immediately?
2. If a follow-up question appeared, did it feel natural or annoying?
3. Did they find and actually use the **Copy summary** button?
4. Did the `quote_checklist` and `questions_to_ask` feel practical or too wordy on mobile?
5. Did they trust a `self_check_first` / `no_service_needed` answer, or did they still feel unsure?

---

## 3. Senior Developer Post-MVP Polish Backlog (Optional After MVP Sign-off)

Once the MVP passes all "Done when" criteria, high-ROI polish items if you iterate further:
- **Streaming / Progressive Reveal:** Show a structured skeleton placeholder while Anthropic generates the Need Card so 3–5s latency feels instant.
- **One-Tap WhatsApp Share Link:** In India's home-services context (Urban Company / local technicians), a `https://wa.me/?text=<url_encoded_provider_brief>` link next to "Copy summary" is often even faster on mobile than copy-pasting. *(Keep neutral—never pre-fill any specific phone number or brand.)*
- **Voice-to-Text Note:** Note for v2—mobile users often prefer speaking `"AC awaz kar raha hai"` rather than typing.

---

## 4. Final "Done When" Sign-Off (Section 13)

- [ ] Public Streamlit URL works end-to-end on real household needs.
- [ ] Eval results exist in `evals/results.md` for tool choice, over-nudge (`<= 10%`), safety (`100%`), and format/rules, with prompt version history.
- [ ] App never books, messages, quotes prices, or mentions discounts/policies.
- [ ] 3 real target-segment users have tried the live app and their honest feedback is documented.

# Phase 0: Project Setup & Early Streamlit Deployment

> **Goal:** Establish the Python/Streamlit workspace, configure secrets safely, and deploy a minimal working shell to **Streamlit Community Cloud** early so the public URL exists before feature work begins (matching Build Step 1 of the brief).

---

## 1. Prerequisites & Environment

- Python **3.11** (recommended for Streamlit Cloud compatibility and fast cold starts).
- GitHub repository (required by Streamlit Community Cloud for continuous deploy from `main`).
- Anthropic API key with a **hard monthly spend limit** configured in the Anthropic Console *before* sharing the public URL.

### Recommended `requirements.txt`

```txt
streamlit>=1.40.0,<2.0.0
anthropic>=0.45.0,<1.0.0
pydantic>=2.7.0,<3.0.0
streamlit-local-storage>=0.0.25
requests>=2.32.0
```

> **Senior Dev Note:** Pin major/minor ranges so Streamlit Cloud rebuilds do not silently break on a major SDK bump. Avoid heavy ML/data dependencies (`pandas`, `numpy`, `scipy`) in the runtime app—keep them out of `requirements.txt` so cold boots take <3 seconds. Keep eval-only tools (if any) in `requirements-dev.txt`.

---

## 2. Configuration Files

### `.python-version`
```text
3.11
```

### `.gitignore`
```gitignore
.streamlit/secrets.toml
.env
__pycache__/
*.pyc
.venv/
.DS_Store
```

### `.streamlit/config.toml`
Configure a crisp, accessible light theme and disable usage stats & noisy error tracebacks in production:

```toml
[theme]
base = "light"
primaryColor = "#1D4ED8"
backgroundColor = "#F8FAFC"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#0F172A"
font = "sans serif"

[client]
showErrorDetails = false
toolbarMode = "minimal"

[browser]
gatherUsageStats = false
```

### `.streamlit/secrets.toml.example` (Commit this template, NOT `secrets.toml`)
```toml
ANTHROPIC_API_KEY = "sk-ant-..."
ANTHROPIC_MODEL = "claude-sonnet-4-5" # Override via secret/env without code edits
RATE_LIMIT_SALT = "change-me-to-a-random-string"
DAILY_REQUEST_CAP = 500
# Optional Upstash Redis REST (if using distributed rate limiting)
UPSTASH_REDIS_REST_URL = ""
UPSTASH_REDIS_REST_TOKEN = ""
```

> **Senior Dev Note on Model Naming:** The brief mentions `claude-sonnet-5-5` as default in an environment variable. Always verify the exact active Anthropic model ID available on your API key and read `ANTHROPIC_MODEL` from `st.secrets` / `os.getenv` so you can hot-swap model IDs in Streamlit Cloud Secrets without redeploying code.

---

## 3. Minimal Shell `app.py` (Step 1 Verification)

Create a minimal `app.py` to verify Streamlit Cloud deployment and public accessibility immediately:

```python
import streamlit as st

st.set_page_config(
    page_title="Need Card — Home Fix Triage",
    page_icon="🛠️",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.title("Need Card")
st.caption("What needs fixing at home? Get clear next steps before you book.")
st.info("Setup complete. Need Card engine coming in Phase 1–4.")
st.markdown("---")
st.caption(
    "Independent prototype. Not affiliated with Urban Company. "
    "Not a substitute for a licensed professional."
)
```

---

## 4. Early Streamlit Community Cloud Deployment (Human Step)

1. Push the initial scaffold (`app.py`, `requirements.txt`, `.python-version`, `.streamlit/config.toml`, `.gitignore`) to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io), connect the repository, select `app.py`, and deploy.
3. Open **App Settings → Secrets** in Streamlit Cloud and paste your `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`.
4. Open the generated public URL in an **Incognito/Private browser window** and on a **mobile phone** to verify:
   - No login wall appears.
   - Page loads cleanly with the footer visible.

---

## Phase 0 Exit Criteria

- [ ] Local `streamlit run app.py` starts without warnings.
- [ ] `.streamlit/secrets.toml` is gitignored and never committed.
- [ ] Public Streamlit URL is live and accessible without authentication.

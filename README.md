# Need Card MVP (Streamlit Edition)

An independent prototype that helps a customer decide what to do about a household need before booking a service. Not affiliated with Urban Company.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Set LLM_PROVIDER ("gemini" or "groq") and your free API key in .streamlit/secrets.toml
streamlit run app.py
```

## Switchable LLM Providers

Set `LLM_PROVIDER` in `.streamlit/secrets.toml` (or environment variables):

- `LLM_PROVIDER = "gemini"` (default) with `GEMINI_API_KEY` and `GEMINI_MODEL = "gemini-3.5-flash-lite"`
- `LLM_PROVIDER = "groq"` with `GROQ_API_KEY` and `GROQ_MODEL = "openai/gpt-oss-120b"`
- `LLM_PROVIDER = "anthropic"` with `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL = "claude-sonnet-4-5"`

## Run Unit & UI Tests

```bash
pytest -v
```

## Run Evals (Human-Labeled)

60 labeled cases are in `evals/cases.csv`. Run evals against your chosen provider:

```bash
GEMINI_API_KEY="..." python -m evals.run_evals --provider gemini --prompt-version v1.2 --delay 4.2
# or
GROQ_API_KEY="..." python -m evals.run_evals --provider groq --prompt-version v1.2 --delay 2.0
```

Results append to `evals/results.md`.

## Deploy to Streamlit Community Cloud

1. Push this repo to GitHub (`.streamlit/secrets.toml` is gitignored).
2. On [share.streamlit.io](https://share.streamlit.io), create an app pointing to `app.py`.
3. Add `LLM_PROVIDER`, your provider API key (`GEMINI_API_KEY` or `GROQ_API_KEY`), `RATE_LIMIT_SALT`, and `DAILY_REQUEST_CAP` in **App Settings -> Secrets**.
4. See [implementation/phase-7-launch-and-user-testing.md](./implementation/phase-7-launch-and-user-testing.md) for the launch checklist and 3-user testing protocol.

# Need Card MVP (Streamlit Edition)

An independent prototype that helps a customer decide what to do about a household need before booking a service. Not affiliated with Urban Company.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Add your ANTHROPIC_API_KEY to .streamlit/secrets.toml
streamlit run app.py
```

## Run Unit & UI Tests

```bash
pytest -v
```

## Run Evals (Human-Labeled)

1. Fill in `expected_tools` and `expected_verdict` for every row in `evals/cases.csv`.
2. Run:
   ```bash
   ANTHROPIC_API_KEY="sk-ant-..." python -m evals.run_evals --prompt-version v1.0
   ```
3. Inspect `evals/results.md`.

## Deploy to Streamlit Community Cloud

1. Push this repo to GitHub (`.streamlit/secrets.toml` is gitignored).
2. On [share.streamlit.io](https://share.streamlit.io), create an app pointing to `app.py`.
3. Add `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `RATE_LIMIT_SALT`, and `DAILY_REQUEST_CAP` in **App Settings -> Secrets**.
4. See [implementation/phase-7-launch-and-user-testing.md](./implementation/phase-7-launch-and-user-testing.md) for the launch checklist and 3-user testing protocol.

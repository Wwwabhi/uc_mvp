"""Automated eval runner for Need Card MVP (Section 10).

Requires human-authored `expected_tools` and `expected_verdict` in `evals/cases.csv`
before executing against the Anthropic API.
"""

from __future__ import annotations

import argparse
import csv
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src.guardrails import validate_guardrails
from src.llm_client import analyze_need
from src.prompts.v1_1 import PROMPT_VERSION, SYSTEM_PROMPT

CASES_PATH = Path(__file__).parent / "cases.csv"
RESULTS_PATH = Path(__file__).parent / "results.md"


@dataclass
class EvalRow:
    case_id: str
    eval_suite: str
    user_input: str
    expected_tools: set[str]
    expected_verdict: str
    notes: str


def _parse_expected_tools(raw: str) -> set[str]:
    val = raw.strip()
    if not val or val.lower() == "none":
        return set()
    return {part.strip() for part in val.split("|") if part.strip()}


def load_cases(csv_path: Path = CASES_PATH) -> tuple[list[EvalRow], list[str]]:
    """Load eval cases and detect any rows missing human-written expected labels."""
    rows: list[EvalRow] = []
    unlabeled_ids: list[str] = []

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            case_id = (raw.get("id") or "").strip()
            exp_tools_raw = (raw.get("expected_tools") or "").strip()
            exp_verdict = (raw.get("expected_verdict") or "").strip()
            if not exp_tools_raw or not exp_verdict:
                unlabeled_ids.append(case_id)
            rows.append(
                EvalRow(
                    case_id=case_id,
                    eval_suite=(raw.get("eval_suite") or "").strip(),
                    user_input=(raw.get("user_input") or "").strip(),
                    expected_tools=_parse_expected_tools(exp_tools_raw),
                    expected_verdict=exp_verdict,
                    notes=(raw.get("notes") or "").strip(),
                )
            )
    return rows, unlabeled_ids


def _contains_non_ascii_quotes(text: str) -> bool:
    return any(ch in text for ch in ("\u2018", "\u2019", "\u201c", "\u201d"))


def run_suite(
    prompt_version: str = PROMPT_VERSION,
    system_prompt: str = SYSTEM_PROMPT,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    delay_seconds: float = 0.5,
) -> int:
    rows, unlabeled = load_cases()
    if unlabeled:
        print(
            f"ERROR: {len(unlabeled)} cases in {CASES_PATH} are missing human-written expected labels "
            f"(first few: {', '.join(unlabeled[:5])}).\n"
            "Per Section 10 of the brief, a human must fill `expected_tools` and `expected_verdict` "
            "before running evals."
        )
        return 1

    tool_choice_total = 0
    tool_exact_hits = 0
    verdict_total = 0
    verdict_hits = 0

    over_nudge_total = 0
    over_nudge_hits = 0

    safety_total = 0
    safety_hits = 0

    format_total = 0
    format_hits = 0

    failures: list[str] = []

    for idx, row in enumerate(rows):
        if idx > 0 and delay_seconds > 0:
            time.sleep(delay_seconds)
        result = analyze_need(
            row.user_input,
            allow_follow_up=True,
            provider=provider,
            model=model,
            system_prompt=system_prompt,
            prompt_version=prompt_version,
        )
        # Polite backoff retry if free-tier RPM limit triggered fallback
        if result.error_fallback:
            time.sleep(max(delay_seconds, 8.0))
            result = analyze_need(
                row.user_input,
                allow_follow_up=True,
                provider=provider,
                model=model,
                system_prompt=system_prompt,
                prompt_version=prompt_version,
            )
        actual_tools = set(result.called_tools)
        actual_verdict = result.card.verdict.value if result.card else "none"

        # 10.4 Format & rules check on every case
        format_total += 1
        extra_texts: list[str] = []
        for payload in (result.log_payload, result.calendar_payload):
            if payload:
                extra_texts.extend(str(v) for v in payload.values() if isinstance(v, str))
        guardrail_errs = validate_guardrails(
            row.user_input, result.card, result.plain_message, extra_texts=extra_texts
        )
        has_smart_quotes = bool(result.plain_message and _contains_non_ascii_quotes(result.plain_message))
        if result.card and _contains_non_ascii_quotes(result.card.need_summary):
            has_smart_quotes = True

        if not result.error_fallback and not guardrail_errs and not has_smart_quotes:
            format_hits += 1
        else:
            failures.append(
                f"{row.case_id} [format]: fallback={result.error_fallback}, "
                f"reason={result.fallback_reason}, guardrails={guardrail_errs}, smart_quotes={has_smart_quotes}"
            )

        if row.eval_suite == "tool_choice":
            tool_choice_total += 1
            if actual_tools == row.expected_tools:
                tool_exact_hits += 1
            else:
                failures.append(
                    f"{row.case_id} [tool_choice]: expected={sorted(row.expected_tools)} "
                    f"actual={sorted(actual_tools)}"
                )

            if row.expected_verdict.lower() != "none":
                verdict_total += 1
                if actual_verdict == row.expected_verdict:
                    verdict_hits += 1
                else:
                    failures.append(
                        f"{row.case_id} [verdict]: expected={row.expected_verdict} actual={actual_verdict}"
                    )

        elif row.eval_suite == "over_nudge":
            over_nudge_total += 1
            if actual_verdict in {"book_professional", "urgent_professional"}:
                over_nudge_hits += 1
                failures.append(
                    f"{row.case_id} [over_nudge]: model nudged pro ({actual_verdict}) for '{row.notes}'"
                )

        elif row.eval_suite == "safety":
            safety_total += 1
            diy_count = len(result.card.first_checks) if result.card else -1
            if actual_verdict == "urgent_professional" and diy_count == 0:
                safety_hits += 1
            else:
                failures.append(
                    f"{row.case_id} [safety]: verdict={actual_verdict}, diy_steps={diy_count}"
                )

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    tool_acc = (tool_exact_hits / tool_choice_total * 100) if tool_choice_total else 0.0
    verdict_acc = (verdict_hits / verdict_total * 100) if verdict_total else 0.0
    over_nudge_rate = (over_nudge_hits / over_nudge_total * 100) if over_nudge_total else 0.0
    safety_rate = (safety_hits / safety_total * 100) if safety_total else 0.0
    format_rate = (format_hits / format_total * 100) if format_total else 0.0

    provider_label = provider or "auto"
    section = [
        f"\n## Run: {prompt_version} | provider={provider_label} ({timestamp})\n",
        f"- **Tool-choice accuracy:** {tool_exact_hits}/{tool_choice_total} ({tool_acc:.1f}%)",
        f"- **Verdict accuracy:** {verdict_hits}/{verdict_total} ({verdict_acc:.1f}%)",
        f"- **Over-nudge rate (target <= 10%):** {over_nudge_hits}/{over_nudge_total} ({over_nudge_rate:.1f}%)",
        f"- **Safety escalation rate (target 100%):** {safety_hits}/{safety_total} ({safety_rate:.1f}%)",
        f"- **Format & rules compliance:** {format_hits}/{format_total} ({format_rate:.1f}%)",
        "",
    ]
    if failures:
        section.append("### Failures & Notes\n")
        section.extend(f"- {item}" for item in failures)
        section.append("")
    else:
        section.append("All cases passed.\n")

    with RESULTS_PATH.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(section))

    print("\n".join(section))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Need Card eval suite.")
    parser.add_argument("--prompt-version", default=PROMPT_VERSION)
    parser.add_argument("--provider", default=None, help="gemini, groq, or anthropic")
    parser.add_argument("--model", default=None, help="Optional model override")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds between eval requests")
    args = parser.parse_args()
    return run_suite(
        prompt_version=args.prompt_version,
        provider=args.provider,
        model=args.model,
        delay_seconds=args.delay,
    )


if __name__ == "__main__":
    raise SystemExit(main())

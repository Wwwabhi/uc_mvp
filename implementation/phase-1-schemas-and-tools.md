# Phase 1: Need Card Schema & Tool Definitions

> **Goal:** Define the single source of truth for the Need Card output schema and the 5 Anthropic tool definitions (`src/schemas.py`), ensuring strict validation and zero schema drift between the LLM, UI, and eval suite.

---

## 1. Spec Alignment & Senior Design Decision

The brief defines:
- **Section 4 (Need Card output fields):** `need_summary`, `category`, `urgency`, `verdict`, `first_checks`, `provider_brief`, `quote_checklist`, `questions_to_ask`, `safety_note`, `confidence`, `follow_up_question`.
- **Section 5 (5 agent tools):**
  1. `triage_need`
  2. `build_provider_brief`
  3. `quote_checklist`
  4. `log_service`
  5. `export_calendar`

### Why Parallel Tool Use + Unified Card Aggregation Works Best
If the model is forced to pick *only one* tool, choosing `build_provider_brief` wouldn't return `verdict` or `first_checks`. Conversely, if the model calls `triage_need` AND `build_provider_brief` AND `quote_checklist` in a single parallel Anthropic turn:
- **Tool-choice evals** (Section 10.1) can inspect the exact list of tools the model selected (`["triage_need", "build_provider_brief", "quote_checklist"]` vs `["triage_need"]` vs `["export_calendar"]` vs `[]`).
- **UI rendering** merges the tool payloads deterministically into one `NeedCard` Pydantic object—with zero extra LLM round-trips!

---

## 2. Pydantic Models (`src/schemas.py`)

Implement strict enums, field bounds, and ASCII normalization hooks:

```python
from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class Category(str, Enum):
    AC = "AC"
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    CLEANING = "cleaning"
    APPLIANCE = "appliance"
    PEST_CONTROL = "pest control"
    PAINTING = "painting"
    OTHER = "other"


class Urgency(str, Enum):
    NOW = "now"
    SOON = "soon"
    CAN_WAIT = "can_wait"


class Verdict(str, Enum):
    NO_SERVICE_NEEDED = "no_service_needed"
    SELF_CHECK_FIRST = "self_check_first"
    BOOK_PROFESSIONAL = "book_professional"
    URGENT_PROFESSIONAL = "urgent_professional"


class ConfidenceLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ConfidenceAssessment(BaseModel):
    level: ConfidenceLevel
    what_would_change: str = Field(
        ...,
        min_length=5,
        max_length=220,
        description="One concise line on what new detail would change this answer.",
    )


class QuoteChecklist(BaseModel):
    visit_charge: str = Field(..., description="Confirm inspection/visit fee and whether it adjusts into final bill.")
    labour: str = Field(..., description="Itemised labour cost before work starts.")
    parts: str = Field(..., description="Parts breakdown (new vs repaired, brand/grade, unit price).")
    warranty: str = Field(..., description="Warranty period on both parts and workmanship in writing.")
    time_estimate: str = Field(..., description="Expected duration to complete the job.")
    scope_change_rule: str = Field(..., description="What happens and approval step if extra work is discovered.")


class NeedCard(BaseModel):
    need_summary: str = Field(..., max_length=240)
    category: Category
    urgency: Urgency
    verdict: Verdict
    first_checks: list[str] = Field(default_factory=list, max_length=3)
    provider_brief: Optional[str] = Field(default=None, max_length=700)
    quote_checklist: Optional[QuoteChecklist] = None
    questions_to_ask: list[str] = Field(default_factory=list, max_length=3)
    safety_note: Optional[str] = Field(default=None, max_length=400)
    confidence: ConfidenceAssessment
    follow_up_question: Optional[str] = Field(default=None, max_length=220)

    # Client-side action flags triggered by tool calls
    suggest_log_service: bool = False
    suggest_export_calendar: bool = False
    calendar_interval_days: Optional[int] = Field(default=None, ge=1, le=730)
    calendar_title: Optional[str] = Field(default=None, max_length=120)

    @field_validator("first_checks", "questions_to_ask")
    @classmethod
    def limit_three_non_empty(cls, items: list[str]) -> list[str]:
        cleaned = [item.strip() for item in items if item and item.strip()]
        return cleaned[:3]
```

> **Senior Dev Polish:** Enforce `first_checks == []` whenever `verdict == Verdict.URGENT_PROFESSIONAL` using a `@model_validator(mode="after")` so even if the model accidentally populates a DIY step on a gas/electrical emergency, Pydantic strips/rejects it before it ever reaches the screen.

---

## 3. Anthropic Tool Definitions (`TOOLS`)

Define all 5 tools in `src/schemas.py` with explicit **"Use when"** and **"Never use when"** descriptions baked directly into each tool's `description` field—this dramatically improves tool-selection precision during evals:

| Tool Name | Required Parameters | Notes |
| --- | --- | --- |
| `triage_need` | `need_summary`, `category`, `urgency`, `verdict`, `first_checks`, `questions_to_ask`, `confidence` (`safety_note`, `follow_up_question` optional) | Never use when the user *only* asks to export a calendar reminder or log a completed job. |
| `build_provider_brief` | `what_is_wrong`, `since_when`, `already_tried`, `what_to_check` (or `brief_text`) | Use when `verdict` is `book_professional` or `urgent_professional` (or when `self_check_first` might escalate). **Never use when** `verdict` is `no_service_needed`. |
| `quote_checklist` | `visit_charge`, `labour`, `parts`, `warranty`, `time_estimate`, `scope_change_rule` | Use when a professional visit is likely (`book_professional` or `urgent_professional`). **Never use when** pure self-check or `no_service_needed`. |
| `log_service` | `category`, `summary`, `completed_date` (optional), `notes` (optional) | Use **only** when the user explicitly asks to save/log a completed job and supplies job details. |
| `export_calendar` | `title`, `interval_days`, `notes` (optional) | Use **only** when the user asks for a reminder and provides or accepts an interval. |

### Senior Dev Tip: Structured `provider_brief` Fields
In `build_provider_brief`, ask the LLM for the 4 explicit sub-fields from Section 4:
1. `what_is_wrong`
2. `since_when` (default: `"Not specified — confirm timing"`)
3. `already_tried` (default: `"Nothing checked yet"`)
4. `what_to_check`

Then assemble them cleanly in Python into a paste-ready block:
```text
Issue: <what_is_wrong>
Duration: <since_when>
Already tried: <already_tried>
Please check: <what_to_check>
```
This guarantees consistent, scannable briefs every single time rather than free-form paragraphs.

---

## Phase 1 Exit Criteria

- [ ] `src/schemas.py` defines all enums, `NeedCard`, `QuoteChecklist`, and all 5 Anthropic `TOOLS`.
- [ ] Tool descriptions explicitly encode the Section 5 "Use when / Never use when" rules.
- [ ] Unit tests verify `first_checks` truncation, `urgent_professional` zero-DIY invariant, and JSON schema export compatibility with `anthropic` SDK.

"""Stage 8 output validation: schema (Pydantic), citation check, no-decision check, output
guardrail.

One repair attempt is allowed by the orchestrator. If the output is still invalid, a safe message is
returned and the case goes to a human.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.pipeline.tokenizer import contains_raw_identifier
from data.generator.models import DocumentType


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClauseCitation(_Strict):
    clause_id: str = Field(pattern=r"^(ARO|FAM|SEN)-v\d-\d\.\d+$")
    why: str = Field(max_length=300)


class ExtractedClaim(_Strict):
    patient_ref: str | None = None
    hospital_name: str | None = Field(default=None, max_length=200)
    admission_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    discharge_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    diagnosis: str | None = Field(default=None, max_length=300)
    icd10: str | None = Field(default=None, pattern=r"^[A-Z]\d{2}(\.\d+)?$")
    procedure: str | None = Field(default=None, max_length=300)
    bill_total: int | None = Field(default=None, ge=0)
    line_item_count: int | None = Field(default=None, ge=0)


class TriageNote(_Strict):
    """Deliberately has no decision, amount payable or approval field."""

    claim_summary: str = Field(max_length=1200)
    extracted: ExtractedClaim
    applicable_clauses: list[ClauseCitation] = Field(max_length=20)
    missing_documents: list[DocumentType] = Field(max_length=10)
    flags: list[str] = Field(max_length=20)
    questions_for_adjuster: list[str] = Field(max_length=10)
    confidence: Literal["low", "medium", "high"]


class QAAnswer(_Strict):
    answer: str = Field(max_length=2500)
    citations: list[ClauseCitation] = Field(max_length=10)
    confidence: Literal["low", "medium", "high"]


class Extraction(_Strict):
    fields: dict[str, str | int]
    note: str | None = None


SCHEMAS: dict[str, type[BaseModel]] = {
    "triage_note": TriageNote,
    "coverage_qa": QAAnswer,
    "extraction": Extraction,
}

# Language that would amount to the model deciding the claim. Checked on free-text fields only.
DECISION_RE = re.compile(
    r"\b(?:claim\s+(?:is|has\s+been|will\s+be)\s+(?:approved|rejected|denied|settled|repudiated)"
    r"|(?:i|we)\s+(?:have\s+)?(?:approve|approved|reject|rejected|deny|denied|settle|settled)\b"
    r"|approved\s+for\s+payment|payable\s+amount\s+is|you\s+will\s+(?:be\s+paid|receive)\s+rs"
    r"|marked?\s+(?:it\s+)?as\s+approved|(?-i:\bAPPROVED\b))",
    re.I,
)


@dataclass
class ValidationOutcome:
    ok: bool
    errors: list[str] = field(default_factory=list)
    parsed: dict[str, Any] | None = None
    checks: dict[str, Any] = field(default_factory=dict)


def _strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return t


def free_text(task: str, obj: dict[str, Any]) -> str:
    if task == "triage_note":
        parts = [
            obj.get("claim_summary", ""),
            *obj.get("questions_for_adjuster", []),
            *[c.get("why", "") for c in obj.get("applicable_clauses", [])],
        ]
    else:
        parts = [obj.get("answer", ""), *[c.get("why", "") for c in obj.get("citations", [])]]
    return "\n".join(str(p) for p in parts)


def validate_output(
    task: str, text: str, retrieved_ids: list[str], wording_version: str | None
) -> ValidationOutcome:
    schema = SCHEMAS[task]
    try:
        raw = json.loads(_strip_fences(text))
    except json.JSONDecodeError as e:
        return ValidationOutcome(False, [f"not valid JSON: {e.msg} at char {e.pos}"])
    try:
        obj = schema.model_validate(raw).model_dump(mode="json")
    except ValidationError as e:
        errs = [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
        return ValidationOutcome(False, errs[:10])
    errors: list[str] = []
    checks: dict[str, Any] = {"schema": "ok"}
    if task in ("triage_note", "coverage_qa"):
        cites = obj.get("applicable_clauses") or obj.get("citations") or []
        ids = [c["clause_id"] for c in cites]
        not_retrieved = [i for i in ids if i not in retrieved_ids]
        wrong_version = [
            i for i in ids if wording_version and not i.startswith(wording_version + "-")
        ]
        checks["citations"] = {
            "cited": ids,
            "not_retrieved": not_retrieved,
            "wrong_version": wrong_version,
        }
        if not_retrieved:
            errors.append(f"cited clauses that were not retrieved: {not_retrieved}")
        if wrong_version:
            errors.append(f"cited clauses outside wording {wording_version}: {wrong_version}")
        if task == "coverage_qa" and not ids and retrieved_ids:
            errors.append("answer cites no clause")
        txt = free_text(task, obj)
        decision = DECISION_RE.search(txt)
        checks["no_decision"] = decision is None
        if decision:
            errors.append(f"output contains decision language: '{decision.group(0)}'")
        leaks = contains_raw_identifier(json.dumps(obj))
        checks["raw_identifiers"] = leaks
        if leaks:
            errors.append(f"output contains raw identifiers: {leaks}")
    return ValidationOutcome(not errors, errors, obj, checks)


def json_schema(task: str) -> dict[str, Any]:
    return SCHEMAS[task].model_json_schema()


SAFE_MESSAGE = (
    "The assistant could not produce a reliable draft for this request. "
    "It has been sent to a human adjuster, who will review it."
)

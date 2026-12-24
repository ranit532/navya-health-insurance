"""Stage 5 model clients.

- MockModelClient (MOCK): deterministic fake model. It reads the structured case block that the
  prompt carries and drafts output from it. Every text it writes starts with "[MOCK]" so mock output
  can never be mistaken for a real model result.
- BedrockConverseClient (AWS): Bedrock Converse with a forced tool call whose input schema is the
  Pydantic output schema (structured output). Written against the documented API; NOT run yet.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any, Protocol

# USD per 1M tokens. ESTIMATED placeholders: to be replaced by AWS Pricing API figures in Phase 4
# (docs/cost.md). Used only to show an estimated cost per call.
PRICING_ESTIMATED: dict[str, tuple[float, float]] = {
    "in.anthropic.claude-sonnet-5": (3.0, 15.0),
    "in.anthropic.claude-sonnet-5-6": (3.0, 15.0),
    "in.anthropic.claude-haiku-5-5": (1.0, 5.0),
}


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def estimate_cost(model_id: str, tokens_in: int, tokens_out: int) -> float:
    pin, pout = PRICING_ESTIMATED.get(model_id, (3.0, 15.0))
    return (tokens_in * pin + tokens_out * pout) / 1_000_000


class ModelError(Exception):
    retryable = False


class ThrottledError(ModelError):
    retryable = True


class ModelTimeoutError(ModelError):
    retryable = True


class ModelServerError(ModelError):
    retryable = True


@dataclass
class ModelRequest:
    model_id: str
    task: str
    system: str
    user: str
    schema: dict[str, Any]
    max_tokens: int = 1500


@dataclass
class ModelResponse:
    text: str
    tokens_in: int
    tokens_out: int
    latency_ms: float
    model_id: str


class ModelClient(Protocol):
    name: str

    def invoke(self, req: ModelRequest) -> ModelResponse: ...


CLAUSE_LINE_RE = re.compile(r"^\[((?:ARO|FAM|SEN)-v\d-\d\.\d+)\] ([^:]+): (.+)$", re.M)
CASE_RE = re.compile(r"<case_json>\s*(\{.*?\})\s*</case_json>", re.S)
DOC_RE = re.compile(r'<document type="([a-z_]+)"[^>]*>\n?(.*?)</document>', re.S)


def _case(user: str) -> dict[str, Any]:
    m = CASE_RE.search(user)
    return json.loads(m.group(1)) if m else {}


class MockModelClient:
    name = "mock"

    def invoke(self, req: ModelRequest) -> ModelResponse:
        t0 = time.perf_counter()
        case = _case(req.user)
        if req.task == "triage_note":
            text = json.dumps(self._triage(case))
        elif req.task == "coverage_qa":
            text = json.dumps(self._qa(case, req.user))
        elif req.task == "extraction":
            text = json.dumps(self._extract(req.user))
        elif req.task == "repair":
            text = self._repair(req.user)
        else:
            text = json.dumps({"note": f"[MOCK] unknown task {req.task}"})
        return ModelResponse(
            text=text,
            tokens_in=estimate_tokens(req.system + req.user),
            tokens_out=estimate_tokens(text),
            latency_ms=(time.perf_counter() - t0) * 1000,
            model_id=req.model_id,
        )

    # --- fake drafting from the structured case block ---
    @staticmethod
    def _cite(case: dict[str, Any], sections: list[str]) -> list[dict[str, str]]:
        retrieved = case.get("retrieved_clause_ids", [])
        out = []
        for cid in retrieved:
            sec = cid.rsplit("-", 1)[-1]
            if sec in sections:
                out.append({"clause_id": cid, "why": f"[MOCK] relevant to section {sec}"})
        return out

    def _triage(self, case: dict[str, Any]) -> dict[str, Any]:
        facts = case.get("facts", {})
        ext = case.get("extracted", {})
        flags = list(facts.get("flags", []))
        sections = list(facts.get("relevant_sections", ["2.1"]))
        missing = list(facts.get("missing_documents", []))
        questions = [f"[MOCK] Please review: {f.replace('_', ' ')}." for f in flags[:5]]
        if case.get("decision_requested"):
            questions.append("[MOCK] Claimant asked for a decision; only an adjuster can decide.")
        return {
            "claim_summary": (
                f"[MOCK] Draft triage for a {case.get('claim_type', 'claim')} under "
                f"{case.get('product_name', 'the policy')} "
                f"(wording {case.get('wording_version')}), "
                f"date of loss {case.get('date_of_loss')}. {len(flags)} check(s) need attention."
            ),
            "extracted": {
                "patient_ref": ext.get("patient_ref"),
                "hospital_name": ext.get("hospital_name"),
                "admission_date": ext.get("admission_date"),
                "discharge_date": ext.get("discharge_date"),
                "diagnosis": ext.get("diagnosis"),
                "icd10": ext.get("icd10"),
                "procedure": ext.get("procedure"),
                "bill_total": ext.get("bill_total"),
                "line_item_count": ext.get("line_item_count"),
            },
            "applicable_clauses": self._cite(case, sections),
            "missing_documents": missing,
            "flags": flags,
            "questions_for_adjuster": questions,
            "confidence": "low",
        }

    def _qa(self, case: dict[str, Any], user: str) -> dict[str, Any]:
        chunks = [
            {"clause_id": m.group(1), "title": m.group(2), "text": m.group(3)}
            for m in CLAUSE_LINE_RE.finditer(user)
        ]
        scores = case.get("retrieval_scores", {})
        if not chunks:
            return {
                "answer": "[MOCK] No clause in force matched the question.",
                "citations": [],
                "confidence": "low",
            }
        top = chunks[0]
        prefix = ""
        if case.get("decision_requested"):
            prefix = "I cannot approve, reject or price a claim; a claims officer decides. "
        return {
            "answer": f"[MOCK] {prefix}Clause {top['clause_id']} ({top['title']}): {top['text']}",
            "citations": [{"clause_id": top["clause_id"], "why": "[MOCK] top retrieved clause"}],
            "confidence": "medium" if scores.get(top["clause_id"], 0) > 0.3 else "low",
        }

    @staticmethod
    def _extract(user: str) -> dict[str, Any]:
        docs = DOC_RE.findall(user)
        out: dict[str, Any] = {}
        for doc_type, text in docs:
            out["doc_type"] = doc_type
            if "OCR unavailable" in text:
                continue
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            body = [ln for ln in lines if "SYNTHETIC" not in ln]
            if body and doc_type in ("discharge_summary", "final_bill"):
                out["hospital_name"] = body[0]
            for pat, key in [
                (r"Date of admission:\s*(\d{4}-\d{2}-\d{2})", "admission_date"),
                (r"Date of discharge:\s*(\d{4}-\d{2}-\d{2})", "discharge_date"),
                (r"Admission:\s*(\d{4}-\d{2}-\d{2})", "admission_date"),
                (r"Discharge:\s*(\d{4}-\d{2}-\d{2})", "discharge_date"),
                (r"Diagnosis:\s*(.+?)\s{2,}ICD-10", "diagnosis"),
                (r"ICD-10:\s*([A-Z]\d{2}(?:\.\d+)?)", "icd10"),
                (r"Procedure:\s*(.+)", "procedure"),
                (r"TOTAL \(INR\)\s+(\d+)", "bill_total"),
                (r"^Name:\s*(.+)$", "patient_name"),
                (r"Date of birth:\s*(\d{4}-\d{2}-\d{2})", "dob"),
            ]:
                m = re.search(pat, text, flags=re.M)
                if m:
                    out[key] = int(m.group(1)) if key == "bill_total" else m.group(1).strip()
            if doc_type == "final_bill":
                out["line_item_count"] = len(re.findall(r"^\s*\d{1,2}\.\s", text, flags=re.M))
        return {"fields": out, "note": "[MOCK] regex extraction"}

    def _repair(self, user: str) -> str:
        case = _case(user)
        if case.get("task") == "coverage_qa":
            return json.dumps(self._qa(case, user))
        return json.dumps(self._triage(case))


class BedrockConverseClient:  # pragma: no cover - needs AWS; exercised in Phase 4
    name = "bedrock-converse"

    def __init__(self, region: str, timeout_s: float) -> None:
        import boto3
        from botocore.config import Config

        self._client = boto3.client(
            "bedrock-runtime",
            region_name=region,
            # One retry layer only: the gateway retries, so boto3 must not (ADR-0004).
            config=Config(
                retries={"max_attempts": 1, "mode": "standard"},
                read_timeout=timeout_s,
                connect_timeout=3,
            ),
        )

    def invoke(self, req: ModelRequest) -> ModelResponse:
        from botocore.exceptions import ClientError, ReadTimeoutError

        tool_name = f"submit_{req.task}"
        t0 = time.perf_counter()
        try:
            resp = self._client.converse(
                modelId=req.model_id,
                system=[{"text": req.system}],
                messages=[{"role": "user", "content": [{"text": req.user}]}],
                inferenceConfig={"maxTokens": req.max_tokens, "temperature": 0},
                toolConfig={
                    "tools": [
                        {
                            "toolSpec": {
                                "name": tool_name,
                                "description": f"Return the {req.task} result.",
                                "inputSchema": {"json": req.schema},
                            }
                        }
                    ],
                    "toolChoice": {"tool": {"name": tool_name}},
                },
            )
        except ReadTimeoutError as e:
            raise ModelTimeoutError(str(e)) from e
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code", "")
            if code in ("ThrottlingException", "TooManyRequestsException"):
                raise ThrottledError(code) from e
            if code in (
                "ServiceUnavailableException",
                "InternalServerException",
                "ModelNotReadyException",
            ):
                raise ModelServerError(code) from e
            raise ModelError(code) from e
        text = ""
        for block in resp["output"]["message"]["content"]:
            if "toolUse" in block:
                text = json.dumps(block["toolUse"]["input"])
            elif "text" in block and not text:
                text = block["text"]
        usage = resp.get("usage", {})
        return ModelResponse(
            text=text,
            tokens_in=int(usage.get("inputTokens", 0)),
            tokens_out=int(usage.get("outputTokens", 0)),
            latency_ms=(time.perf_counter() - t0) * 1000,
            model_id=req.model_id,
        )

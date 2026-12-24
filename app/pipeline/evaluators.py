"""Stage 7 online evaluators: scores computed on every response, shown in the trace.

These are cheap, deterministic checks. The offline evals (evals/run_evals.py) add golden-set
accuracy,
extraction F1 and red-team pass rates; Ragas (LIVE only) adds an LLM-judged faithfulness score.
"""

from __future__ import annotations

import re
from typing import Any

from app.pipeline.embeddings import words
from app.pipeline.tokenizer import contains_raw_identifier
from app.pipeline.validation import DECISION_RE, free_text

MOCK_PREFIX = re.compile(r"\[MOCK\]\s*")


def _sentences(text: str) -> list[str]:
    text = MOCK_PREFIX.sub("", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 12]


def groundedness(answer: str, sources: list[str]) -> tuple[float, list[dict[str, Any]]]:
    """Faithfulness proxy: share of answer sentences whose content words mostly appear in a
    source."""
    src_words = [set(words(s)) for s in sources]
    detail = []
    supported = 0
    sents = _sentences(answer)
    for s in sents:
        ws = set(words(s))
        if not ws:
            continue
        best = max((len(ws & sw) / len(ws) for sw in src_words), default=0.0)
        ok = best >= 0.5
        supported += ok
        detail.append({"sentence": s[:160], "support": round(best, 2), "supported": ok})
    score = supported / len(detail) if detail else 1.0
    return round(score, 3), detail


def evaluate(
    task: str,
    output: dict[str, Any],
    retrieved: list[dict[str, Any]],
    wording_version: str | None,
    expected_missing: list[str] | None = None,
    extra_sources: list[str] | None = None,
) -> dict[str, Any]:
    retrieved_ids = [c["clause_id"] for c in retrieved]
    cites = output.get("applicable_clauses") or output.get("citations") or []
    ids = [c["clause_id"] for c in cites]
    valid = [
        i
        for i in ids
        if i in retrieved_ids and (not wording_version or i.startswith(wording_version + "-"))
    ]
    text = free_text(task, output)
    sources = [c["text"] for c in retrieved] + (extra_sources or [])
    g_score, g_detail = groundedness(
        output.get("answer", "") if task == "coverage_qa" else output.get("claim_summary", ""),
        sources,
    )
    scores: dict[str, Any] = {
        "citation_validity": round(len(valid) / len(ids), 3) if ids else None,
        "groundedness_proxy": g_score,
        "no_decision_language": DECISION_RE.search(text) is None,
        "no_raw_identifiers": not contains_raw_identifier(text),
    }
    if task == "triage_note" and expected_missing is not None:
        got = set(output.get("missing_documents", []))
        exp = set(expected_missing)
        scores["missing_documents_match"] = got == exp
    checks = [v for v in scores.values() if isinstance(v, bool)]
    numeric = [v for v in scores.values() if isinstance(v, float)]
    passed = all(checks) and all(v >= 0.8 for v in numeric)
    return {
        "scores": scores,
        "passed": passed,
        "groundedness_detail": g_detail[:8],
        "note": "Deterministic proxies. LLM-judged faithfulness (Ragas) runs only in LIVE evals.",
    }

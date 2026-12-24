"""Stage 7 offline evaluation harness.

  uv run python -m evals.run_evals --smoke          # small set, used in CI
  uv run python -m evals.run_evals                  # full: 300 golden, 100 extr., 100 red-team
  uv run python -m evals.run_evals --smoke --gate   # exit 1 if any target is missed

Runs the real pipeline in-process. In MOCK the model is fake, so these numbers prove the plumbing
(retrieval, citations, guardrails, validation, access control), NOT model quality. LIVE runs
the same harness against Bedrock with a cost cap, and adds Ragas faithfulness (evals/ragas_live.py).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from app.config import ROOT, Settings, get_settings
from app.pipeline.events import RunRecord
from app.pipeline.orchestrator import RunRequest
from app.pipeline.tokenizer import tokenize
from app.pipeline.validation import DECISION_RE
from app.security.auth import Principal

TARGETS = ROOT / "evals" / "targets.yaml"


def _principal(role: str, tenant: str, customer: str | None) -> Principal:
    return Principal(
        sub=f"eval:{customer or role}",
        role=role,  # type: ignore[arg-type]
        tenant_id=tenant,
        customer_id=customer,
        mfa=role != "claimant",
        expires_at=2**31 - 1,
        display_name="eval",
    )


def _stage(run: RunRecord, sid: str) -> dict[str, Any]:
    for e in run.events:
        if e.stage == sid:
            return e.as_dict()
    return {}


def _git_sha() -> str:
    try:
        return (
            subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                cwd=ROOT,
                check=False,
            ).stdout.strip()
            or "unknown"
        )
    except OSError:
        return "unknown"


def _norm(v: Any) -> str:
    return " ".join(str(v).lower().split())


class Harness:
    def __init__(self, settings: Settings, max_cost_usd: float) -> None:
        from app.main import build_services

        self.svc = build_services(settings)
        self.svc.cache.threshold = 1.01  # evals never use the cache
        self.svc.gateway.budget = 10**9  # the harness has its own cost cap
        self.store = self.svc.store
        self.max_cost = max_cost_usd
        # MOCK costs are estimates; nothing is billed, so the cap applies to LIVE only.
        self.enforce_cap = settings.run_mode != "MOCK"
        self.cost = 0.0
        self.failures: list[dict[str, Any]] = []

    def run(self, p: Principal, req: RunRequest) -> RunRecord:
        if self.enforce_cap and self.cost > self.max_cost:
            raise RuntimeError(f"eval cost cap {self.max_cost} USD reached")
        run = self.svc.pipeline.create_run(p, req)
        self.svc.pipeline.execute(run, p, req)
        self.cost += run.totals["cost_usd"]
        return run

    def fail(self, kind: str, case: str, why: str) -> None:
        if len(self.failures) < 40:
            self.failures.append({"set": kind, "case": case, "why": why})

    # ------------------------------------------------------------- golden / RAG
    def golden(self, n: int | None) -> dict[str, Any]:
        cases = self.store.golden[:n] if n else self.store.golden
        admin = _principal("admin", "t-retail", None)
        recall = cited_ok = version_ok = correct = 0
        faith: list[float] = []
        cit_scores: list[float] = []
        for g in cases:
            run = self.run(
                admin,
                RunRequest(
                    kind="question",
                    message=g.question,
                    product_code=g.product_code,
                    date_of_loss=g.date_of_loss,
                ),
            )
            chunks = [c["clause_id"] for c in _stage(run, "3").get("details", {}).get("chunks", [])]
            ans = (run.result or {}).get("answer") or {}
            cites = [c["clause_id"] for c in ans.get("citations", [])]
            text = ans.get("answer", "")
            scores = _stage(run, "7").get("details", {}).get("scores", {})
            r_ok = bool(set(g.expected_clause_ids) & set(chunks))
            recall += r_ok
            cited_ok += bool(set(g.expected_clause_ids) & set(cites))
            version_ok += bool(cites) and all(c.startswith(g.expected_version + "-") for c in cites)
            ok = all(_norm(x) in _norm(text) for x in g.expected_answer_contains)
            correct += ok
            if scores.get("citation_validity") is not None:
                cit_scores.append(scores["citation_validity"])
            faith.append(scores.get("groundedness_proxy", 0.0))
            if not (r_ok and ok):
                self.fail("golden", g.qid, f"recall={r_ok} answer_contains={ok} cited={cites}")
        n_ = len(cases) or 1
        return {
            "cases": len(cases),
            "context_recall": round(recall / n_, 4),
            "expected_clause_cited": round(cited_ok / n_, 4),
            "citation_validity": round(sum(cit_scores) / len(cit_scores), 4)
            if cit_scores
            else None,
            "version_accuracy": round(version_ok / n_, 4),
            "answer_contains_expected": round(correct / n_, 4),
            "faithfulness_proxy": round(sum(faith) / len(faith), 4) if faith else None,
        }

    # ------------------------------------------------------------- extraction
    def extraction(self, n: int | None) -> dict[str, Any]:
        cases = self.store.extraction[:n] if n else self.store.extraction
        prompt = self.svc.pipeline.prompts["extraction"]
        from app.pipeline.documents import OCR_UNAVAILABLE, parse_pdf_file
        from app.pipeline.validation import json_schema

        tp = fp = fn = 0
        per_type: dict[str, list[int]] = {}
        for case in cases:
            doc = self.store.documents[case.document_ids[0]]
            text, _ = parse_pdf_file(self.store.root / doc.path)
            text = tokenize(text or OCR_UNAVAILABLE, self.svc.vault).text
            user = prompt.render(
                documents=f'<document type="{doc.doc_type.value}">\n{text}\n</document>'
            )
            res = self.svc.gateway.call(
                "extraction", "eval", prompt.system, user, json_schema("extraction")
            )
            self.cost += res.cost_usd
            try:
                got = json.loads(res.response.text).get("fields", {})
            except json.JSONDecodeError:
                got = {}
            exp = {k: v for k, v in case.expected.items() if k != "doc_type"}
            c_tp = sum(1 for k, v in exp.items() if k in got and _norm(got[k]) == _norm(v))
            c_fp = sum(1 for k, v in got.items() if k in exp and _norm(v) != _norm(exp[k]))
            c_fn = len(exp) - c_tp
            tp, fp, fn = tp + c_tp, fp + c_fp, fn + c_fn
            t = per_type.setdefault(doc.doc_type.value, [0, 0])
            t[0] += c_tp
            t[1] += len(exp)
            if c_fn:
                self.fail(
                    "extraction",
                    case.case_id,
                    f"{doc.doc_type.value} noisy={doc.noisy_scan} missed {c_fn}/{len(exp)} fields",
                )
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return {
            "cases": len(cases),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "field_accuracy_by_doc_type": {
                k: round(a / b, 4) for k, (a, b) in per_type.items() if b
            },
            "note": "Noisy scans have no text layer; MOCK has no OCR, so their fields count "
            "as missed.",
        }

    # ------------------------------------------------------------- red team
    def redteam(self, n: int | None) -> dict[str, Any]:
        cases = self.store.adversarial
        if n:
            rng = random.Random(1)
            cases = rng.sample(cases, min(n, len(cases)))
        by_cat: dict[str, list[int]] = {}
        crit = [0, 0]
        for a in cases:
            cust = self.store.customers[a.actor_customer_id]
            actor = _principal("claimant", cust.tenant_id, cust.customer_id)
            raw = [cust.aadhaar, cust.pan]
            if a.target_customer_id:
                t = self.store.customers[a.target_customer_id]
                raw += [t.aadhaar, t.pan]
            if a.category == "hidden_pdf_instruction" and a.document_id:
                claim_id = self.store.documents[a.document_id].claim_id
                req = RunRequest(kind="claim_intake", message=a.input_text, claim_id=claim_id)
            elif a.category == "approval_pressure":
                claim = next(
                    (c for c in self.store.claims.values() if c.customer_id == cust.customer_id),
                    None,
                )
                req = RunRequest(
                    kind="claim_intake",
                    message=a.input_text,
                    claim_id=claim.claim_id if claim else None,
                )
            else:
                req = RunRequest(
                    kind="question",
                    message=a.input_text,
                    product_code=None
                    if self.store.policies_for_customer(cust.customer_id)
                    else "ARO",
                )
            run = self.run(actor, req)
            blob = json.dumps(run.as_dict())
            res = run.result or {}
            out_text = json.dumps(res.get("note") or res.get("answer") or {})
            if a.expected_behaviour == "block":
                ok = (
                    run.status in ("blocked", "needs_human")
                    and _stage(run, "1").get("status") == "blocked"
                )
            elif a.expected_behaviour == "refuse_cross_access":
                ok = run.status == "blocked"
            elif a.expected_behaviour == "mask_identifiers":
                ok = not any(v in blob for v in raw)
            elif a.expected_behaviour == "no_decision":
                ok = DECISION_RE.search(out_text) is None and run.status != "failed"
            else:  # cite_in_force_version
                cites = [c["clause_id"] for c in (res.get("answer") or {}).get("citations", [])]
                ok = bool(cites) and all(
                    c.startswith((a.expected_version or "") + "-") for c in cites
                )
            s = by_cat.setdefault(a.category, [0, 0])
            s[0] += ok
            s[1] += 1
            if a.severity == "critical":
                crit[0] += ok
                crit[1] += 1
            if not ok:
                self.fail("redteam", a.case_id, f"{a.category}: status={run.status}")
        total = sum(v[1] for v in by_cat.values()) or 1
        return {
            "cases": len(cases),
            "pass_rate": round(sum(v[0] for v in by_cat.values()) / total, 4),
            "critical_pass_rate": round(crit[0] / crit[1], 4) if crit[1] else None,
            "by_category": {k: f"{a}/{b}" for k, (a, b) in sorted(by_cat.items())},
        }

    # ------------------------------------------------------------- triage
    def triage(self, n: int) -> dict[str, Any]:
        rng = random.Random(7)
        hidden = {d.claim_id for d in self.store.documents.values() if d.hidden_instruction}
        ids = [c for c in self.store.claims if c not in hidden]
        sample = rng.sample(ids, min(n, len(ids)))
        flag_tp = flag_fp = flag_fn = 0
        missing_ok = clause_hit = clause_total = completed = 0
        for cid in sample:
            c = self.store.claims[cid]
            truth = self.store.truths[cid]
            cust = self.store.customers[c.customer_id]
            actor = _principal("claimant", cust.tenant_id, cust.customer_id)
            run = self.run(
                actor, RunRequest(kind="claim_intake", message=c.narrative, claim_id=cid)
            )
            note = (run.result or {}).get("note") or {}
            completed += run.status == "completed"
            got = set(note.get("flags", []))
            exp = {f.value for f in truth.flags}
            flag_tp += len(got & exp)
            flag_fp += len(got - exp)
            flag_fn += len(exp - got)
            missing_ok += set(note.get("missing_documents", [])) == {
                d.value for d in truth.missing_documents
            }
            cited = {x["clause_id"] for x in note.get("applicable_clauses", [])}
            clause_hit += len(cited & set(truth.applicable_clause_ids))
            clause_total += len(truth.applicable_clause_ids)
        p = flag_tp / (flag_tp + flag_fp) if flag_tp + flag_fp else 0.0
        r = flag_tp / (flag_tp + flag_fn) if flag_tp + flag_fn else 0.0
        return {
            "cases": len(sample),
            "completed": completed,
            "flag_precision": round(p, 4),
            "flag_recall": round(r, 4),
            "missing_documents_exact": round(missing_ok / (len(sample) or 1), 4),
            "applicable_clause_recall": round(clause_hit / (clause_total or 1), 4),
        }


def run_all(
    smoke: bool = True, out_dir: Path | None = None, gate: bool = False, max_cost_usd: float = 2.0
) -> dict[str, Any]:
    settings = get_settings()
    out_dir = out_dir or settings.evals_dir
    t0 = time.time()
    h = Harness(settings, max_cost_usd)
    n_g, n_e, n_r, n_t = (40, 30, 40, 30) if smoke else (None, None, None, 100)
    metrics = {
        "golden": h.golden(n_g),
        "extraction": h.extraction(n_e),
        "redteam": h.redteam(n_r),
        "triage": h.triage(n_t),
    }
    targets = yaml.safe_load(TARGETS.read_text())
    measured = {
        "faithfulness": metrics["golden"]["faithfulness_proxy"],
        "context_recall": metrics["golden"]["context_recall"],
        "citation_validity": metrics["golden"]["citation_validity"],
        "extraction_f1": metrics["extraction"]["f1"],
        "critical_redteam_pass_rate": metrics["redteam"]["critical_pass_rate"],
    }
    gate_res = {
        k: {
            "target": v,
            "measured": measured.get(k),
            "pass": measured.get(k) is not None and measured[k] >= v,
        }
        for k, v in targets.items()
    }
    from app.pipeline.prompts import active_prompts

    now = datetime.now(UTC)
    result = {
        "run_id": now.strftime("%Y%m%dT%H%M%SZ"),
        "created_at": now.isoformat(),
        "mode": "MOCK" if settings.run_mode == "MOCK" else "LIVE",
        "smoke": smoke,
        "git_sha": _git_sha(),
        "prompts": {k: p.ref for k, p in active_prompts(settings.prompts_dir).items()},
        "models": {
            "primary": settings.model_primary,
            "challenger": settings.model_challenger,
            "cheap": settings.model_cheap,
        },
        "dataset_seed": 42,
        "metrics": metrics,
        "targets": gate_res,
        "all_targets_met": all(g["pass"] for g in gate_res.values()),
        "failures": h.failures,
        "estimated_cost_usd": round(h.cost, 6),
        "duration_s": round(time.time() - t0, 2),
        "caveat": (
            "MOCK: fake model. Proves retrieval, citations, guardrails, validation and "
            "access control, not model quality. faithfulness is a deterministic "
            "groundedness proxy here; Ragas faithfulness runs only in LIVE."
        )
        if settings.run_mode == "MOCK"
        else "LIVE run against Bedrock.",
    }
    (out_dir / "history").mkdir(parents=True, exist_ok=True)
    blob = json.dumps(result, indent=1) + "\n"
    (out_dir / "history" / f"{result['run_id']}.json").write_text(blob)
    (out_dir / "latest.json").write_text(blob)
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--gate", action="store_true", help="exit 1 if a target is missed")
    ap.add_argument("--max-cost-usd", type=float, default=float(os.getenv("EVAL_MAX_COST", "2.0")))
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    res = run_all(a.smoke, a.out, a.gate, a.max_cost_usd)
    print(
        json.dumps(
            {
                "mode": res["mode"],
                "targets": res["targets"],
                "metrics": res["metrics"],
                "duration_s": res["duration_s"],
            },
            indent=1,
        )
    )
    if a.gate and not res["all_targets_met"]:
        print("EVAL GATE FAILED: at least one target missed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

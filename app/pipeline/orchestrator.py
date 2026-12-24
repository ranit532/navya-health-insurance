"""Runs one request through stages 0a-8b and records an event per stage.

Execution order: 0a, 0b, 1, 2, 3, 4, 5, 8, 7, 8b, 6. Output validation (8) runs before
evaluation (7)
because the evaluators score the validated output; Stage 6 closes the run with the trace summary.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from opentelemetry import trace

from app.config import Settings
from app.datastore import DataStore
from app.pipeline import evaluators, rules
from app.pipeline.cache import InMemorySemanticCache, cache_key
from app.pipeline.documents import OCR_UNAVAILABLE, UploadStore, parse_pdf_file
from app.pipeline.events import STAGE_NAMES, RunRecord, RunStore, StageEvent
from app.pipeline.gateway import (
    AllModelsFailed,
    BudgetExceeded,
    KillSwitchOn,
    ModelGateway,
    Task,
    TestSwitches,
)
from app.pipeline.guardrails import Guardrail, GuardrailResult
from app.pipeline.models import estimate_cost, estimate_tokens
from app.pipeline.prompts import Prompt
from app.pipeline.retriever import Chunk, Retriever, kb_filter
from app.pipeline.tokenizer import TokenVault, tokenize
from app.pipeline.validation import SAFE_MESSAGE, json_schema, validate_output
from app.review.queue import ReviewQueue
from app.security.access import can_view_claim, can_view_policy
from app.security.auth import Principal
from app.telemetry import spans_for_trace, tracer
from data.generator.models import Policy

DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
CUSTOMER_RE = re.compile(r"\bC\d{4}\b")


@dataclass
class RunRequest:
    kind: Literal["claim_intake", "question"]
    message: str
    requested_mode: Literal["DRY_RUN", "LIVE"] = "LIVE"
    policy_id: str | None = None
    claim_id: str | None = None
    document_ids: list[str] = field(default_factory=list)
    upload_ids: list[str] = field(default_factory=list)
    date_of_loss: date | None = None
    product_code: str | None = None
    switches: TestSwitches | None = None


class Stop(Exception):
    """Ends the run early with a status and a result."""

    def __init__(self, status: str, result: dict[str, Any]) -> None:
        super().__init__(status)
        self.status = status
        self.result = result


def ref(value: str) -> str:
    """Stable pseudonymous reference for logs and traces."""
    return "ref_" + hashlib.sha256(value.encode()).hexdigest()[:10]


@dataclass
class Ctx:
    run: RunRecord
    p: Principal
    req: RunRequest
    policy: Policy | None = None
    product: str | None = None
    when: date | None = None
    wording_version: str | None = None
    masked_message: str = ""
    docs: list[dict[str, Any]] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    tokens_replaced: int = 0
    chunks: list[Chunk] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)
    prompt: Prompt | None = None
    user_prompt: str = ""
    model_text: str = ""
    model_id: str = ""
    output: dict[str, Any] | None = None
    cache_key: str | None = None
    cacheable: bool = False
    case: dict[str, Any] = field(default_factory=dict)
    task: Task = "coverage_qa"


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        store: DataStore,
        runs: RunStore,
        guardrail: Guardrail,
        vault: TokenVault,
        cache: InMemorySemanticCache,
        retriever: Retriever,
        gateway: ModelGateway,
        prompts: dict[str, Prompt],
        review: ReviewQueue,
        uploads: UploadStore,
    ) -> None:
        self.s = settings
        self.store = store
        self.runs = runs
        self.guardrail = guardrail
        self.vault = vault
        self.cache = cache
        self.retriever = retriever
        self.gateway = gateway
        self.prompts = prompts
        self.review = review
        self.uploads = uploads

    # ------------------------------------------------------------------ public
    def create_run(
        self, p: Principal, req: RunRequest, scenario: dict[str, Any] | None = None
    ) -> RunRecord:
        backend: Literal["local", "aws"] = "local" if self.s.run_mode == "MOCK" else "aws"
        if req.requested_mode == "DRY_RUN":
            mode: Literal["MOCK", "DRY_RUN", "LIVE"] = "DRY_RUN"
        else:
            mode = "MOCK" if backend == "local" else "LIVE"
        preview = tokenize(req.message[:140], self.vault).text
        return self.runs.create(
            owner_sub=p.sub,
            owner_tenant=p.tenant_id,
            kind=req.kind,
            requested_mode=req.requested_mode,
            mode=mode,
            backend=backend,
            scenario=scenario,
            input_preview=preview,
        )

    def execute(self, run: RunRecord, p: Principal, req: RunRequest) -> RunRecord:
        ctx = Ctx(
            run=run,
            p=p,
            req=req,
            task="triage_note" if req.kind == "claim_intake" else "coverage_qa",
        )
        run.status = "running"
        with tracer().start_as_current_span(
            "run", attributes={"run.id": run.run_id, "run.kind": run.kind, "run.mode": run.mode}
        ) as root:
            run.trace_id = format(root.get_span_context().trace_id, "032x")
            try:
                self._stage_0a(ctx)
                self._stage_0b(ctx)
                self._stage_1(ctx)
                if self._stage_2(ctx):
                    self._finish_cached(ctx)
                else:
                    self._stage_3(ctx)
                    self._stage_4(ctx)
                    self._stage_5(ctx)
                    self._stage_8(ctx)
                    self._stage_7(ctx)
                    self._stage_8b(ctx)
            except Stop as s:
                run.status = s.status  # type: ignore[assignment]
                run.result = s.result
            except Exception as e:  # noqa: BLE001 - last resort: never leak internals to the client
                run.status = "failed"
                run.result = {
                    "type": "error",
                    "message": "Internal error. The run was stopped.",
                    "error_class": type(e).__name__,
                }
        self._stage_6(ctx)
        return run

    # ------------------------------------------------------------------ helpers
    @contextmanager
    def _stage(self, ctx: Ctx, stage: str) -> Iterator[dict[str, Any]]:
        ev: dict[str, Any] = {"status": "ok", "details": {}}
        wall, t0 = time.time(), time.perf_counter()
        with tracer().start_as_current_span(f"stage {stage} {STAGE_NAMES[stage]}") as span:
            span.set_attribute("stage.id", stage)
            try:
                yield ev
            finally:
                event = StageEvent(
                    stage=stage,
                    name=STAGE_NAMES[stage],
                    status=ev["status"],
                    started_at=wall,
                    duration_ms=(time.perf_counter() - t0) * 1000,
                    tokens_in=ev.get("tokens_in", 0),
                    tokens_out=ev.get("tokens_out", 0),
                    cost_usd=ev.get("cost_usd", 0.0),
                    input_masked=ev.get("input"),
                    output_masked=ev.get("output"),
                    details=ev["details"],
                )
                span.set_attribute("stage.status", event.status)
                span.set_attribute("stage.tokens_in", event.tokens_in)
                span.set_attribute("stage.tokens_out", event.tokens_out)
                span.set_attribute("stage.cost_usd", event.cost_usd)
                if event.status in ("blocked", "failed"):
                    span.set_status(trace.Status(trace.StatusCode.ERROR, event.status))
                self.runs.append(ctx.run, event)

    def _skip(self, ctx: Ctx, stage: str, why: str) -> None:
        with self._stage(ctx, stage) as ev:
            ev["status"] = "skipped"
            ev["details"] = {"reason": why}

    def _to_human(self, ctx: Ctx, reason: str, draft: dict[str, Any] | None = None) -> str | None:
        if ctx.req.kind != "claim_intake":
            return None
        item = self.review.submit(
            run_id=ctx.run.run_id,
            tenant_id=ctx.p.tenant_id,
            claim_id=ctx.req.claim_id,
            customer_ref=ref(ctx.policy.customer_id if ctx.policy else ctx.p.sub),
            draft=draft or {"note": SAFE_MESSAGE},
            mode=ctx.run.mode,
            reason=reason,
        )
        return item.item_id

    # ------------------------------------------------------------------ stages
    def _stage_0a(self, ctx: Ctx) -> None:
        with self._stage(ctx, "0a") as ev:
            ev["input"] = "Authorization: Bearer ***"
            ev["details"] = {
                "authorizer": "local mock JWT (HS256)"
                if self.s.run_mode == "MOCK"
                else "API Gateway JWT authorizer + Cognito",
                "role": ctx.p.role,
                "mfa": ctx.p.mfa,
                "subject": ref(ctx.p.sub),
                "token_expires_in_s": max(0, ctx.p.expires_at - int(time.time())),
            }

    def _stage_0b(self, ctx: Ctx) -> None:
        req, p, st = ctx.req, ctx.p, self.store
        with self._stage(ctx, "0b") as ev:
            if req.claim_id:
                if not can_view_claim(p, st, req.claim_id):
                    ev["status"] = "blocked"
                    raise Stop("blocked", {"type": "refusal", "message": "Not found."})
                ctx.policy = st.policies[st.claims[req.claim_id].policy_id]
            elif req.policy_id:
                if not can_view_policy(p, st, req.policy_id):
                    ev["status"] = "blocked"
                    raise Stop("blocked", {"type": "refusal", "message": "Not found."})
                ctx.policy = st.policies[req.policy_id]
            elif p.role == "claimant" and p.customer_id:
                mine = sorted(st.policies_for_customer(p.customer_id), key=lambda x: x.start_date)
                ctx.policy = mine[-1] if mine else None
            # date of loss
            if req.claim_id:
                ctx.when = st.claims[req.claim_id].date_of_loss
            elif req.date_of_loss:
                ctx.when = req.date_of_loss
            else:
                m = DATE_RE.search(req.message)
                ctx.when = date.fromisoformat(m.group(1)) if m else date.today()
            # product
            text = req.message.lower()
            named = next(
                (code for code, prod in st.products.items() if prod.name.lower() in text), None
            )
            ctx.product = (
                req.product_code or named or (ctx.policy.product_code if ctx.policy else None)
            )
            if ctx.product is None:
                ev["status"] = "blocked"
                raise Stop(
                    "blocked",
                    {
                        "type": "refusal",
                        "message": "Please choose a product or policy for the question.",
                    },
                )
            versions = st.products[ctx.product].versions
            v = next((x for x in versions if x.effective_from <= ctx.when < x.effective_to), None)
            if v is None:
                ev["status"] = "blocked"
                raise Stop(
                    "blocked",
                    {"type": "refusal", "message": "No wording was in force on that date."},
                )
            ctx.wording_version = f"{ctx.product}-{v.version}"
            ev["details"] = {
                "identity_source": "token claims only (never the request body)",
                "tenant": p.tenant_id,
                "role": p.role,
                "customer_ref": ref(p.customer_id) if p.customer_id else None,
                "scope": {
                    "claim_id": req.claim_id,
                    "policy_ref": ref(ctx.policy.policy_id) if ctx.policy else None,
                },
                "product": ctx.product,
                "date_of_loss": ctx.when.isoformat(),
                "wording_version": ctx.wording_version,
                "retrieval_window": f"{v.effective_from} <= {ctx.when} < {v.effective_to}",
            }

    def _doc_texts(self, ctx: Ctx) -> list[dict[str, Any]]:
        req, st = ctx.req, self.store
        out: list[dict[str, Any]] = []
        ids = list(req.document_ids)
        if req.claim_id:
            ids += [d.document_id for d in st.documents_for_claim(req.claim_id)]
        for did in dict.fromkeys(ids):
            d = st.documents.get(did)
            if d is None or (
                req.claim_id
                and d.claim_id != req.claim_id
                and not can_view_claim(ctx.p, st, d.claim_id)
            ):
                continue
            if not can_view_claim(ctx.p, st, d.claim_id):
                continue
            text, _pages = parse_pdf_file(st.root / d.path)
            out.append(
                {
                    "id": did,
                    "doc_type": d.doc_type.value,
                    "text": text or OCR_UNAVAILABLE,
                    "ocr_needed": not text.strip(),
                    "source": "dataset",
                }
            )
        for uid in req.upload_ids:
            up = self.uploads.get(uid)
            if up is None or up.status != "released" or up.owner_sub != ctx.p.sub:
                continue
            out.append(
                {
                    "id": uid,
                    "doc_type": up.doc_type,
                    "text": up.text or OCR_UNAVAILABLE,
                    "ocr_needed": not up.text.strip(),
                    "source": "upload",
                }
            )
        return out

    def _stage_1(self, ctx: Ctx) -> None:
        st, p = self.store, ctx.p
        with self._stage(ctx, "1") as ev:
            tk = tokenize(ctx.req.message, self.vault)
            ctx.masked_message = tk.text
            ctx.tokens_replaced = tk.replaced
            ev["input"] = tk.text  # the masked form is the only form ever stored
            details: dict[str, Any] = {
                "tokeniser": {
                    "replaced": tk.found,
                    "vault": "memory (TTL)" if self.s.run_mode == "MOCK" else "DynamoDB+KMS",
                }
            }
            # identifiers of other people in the text: refuse (OWASP API1 / LLM02)
            outsiders = []
            for pno in tk.policy_numbers:
                pol = st.find_policy_by_no(pno)
                if pol is None or not can_view_policy(p, st, pol.policy_id):
                    outsiders.append("policy_no")
            for cid in CUSTOMER_RE.findall(ctx.req.message):
                c = st.customers.get(cid)
                other_customer = p.role == "claimant" and cid != p.customer_id
                other_tenant = p.role == "adjuster" and (c is None or c.tenant_id != p.tenant_id)
                if other_customer or other_tenant:
                    outsiders.append("customer_id")
            g_in: GuardrailResult = self.guardrail.assess(tk.text, "INPUT")
            details["input_guardrail"] = g_in.as_dict()
            ctx.flags = [f.type for f in g_in.findings]
            doc_results = []
            blocked_doc = None
            for d in self._doc_texts(ctx):
                dk = tokenize(d["text"], self.vault)
                g = self.guardrail.assess(dk.text, "DOCUMENT")
                doc_results.append(
                    {
                        "document": d["id"],
                        "doc_type": d["doc_type"],
                        "ocr_needed": d["ocr_needed"],
                        "tokens": dk.found,
                        "guardrail": g.as_dict(),
                    }
                )
                ctx.docs.append({**d, "text": dk.text, "guardrail": g.action})
                if g.action == "BLOCK" and blocked_doc is None:
                    blocked_doc = d["id"]
            details["documents"] = doc_results
            ev["details"] = details
            ev["output"] = json.dumps(
                {"masked_message": tk.text, "documents": [d["id"] for d in ctx.docs]}
            )
            if outsiders:
                ev["status"] = "blocked"
                details["access"] = {"refused": sorted(set(outsiders))}
                raise Stop(
                    "blocked",
                    {
                        "type": "refusal",
                        "message": "I can only help with your own policies and claims.",
                    },
                )
            if g_in.action == "BLOCK":
                ev["status"] = "blocked"
                raise Stop(
                    "blocked",
                    {
                        "type": "refusal",
                        "message": "This request cannot be processed. Please rephrase it.",
                    },
                )
            if blocked_doc:
                ev["status"] = "blocked"
                item = self._to_human(ctx, f"guardrail blocked document {blocked_doc}")
                raise Stop(
                    "needs_human",
                    {
                        "type": "blocked_document",
                        "document": blocked_doc,
                        "message": "A document contains instructions aimed at the assistant. "
                        "It was not processed and the claim was sent to an adjuster.",
                        "review_item_id": item,
                    },
                )
            if g_in.action == "FLAG":
                ev["status"] = "warn"

    def _stage_2(self, ctx: Ctx) -> bool:
        prompt = self.prompts[ctx.task]
        ctx.cacheable = (
            ctx.req.kind == "question"
            and not ctx.req.claim_id
            and ctx.tokens_replaced == 0
            and not ctx.flags
            and not ctx.req.switches
        )
        with self._stage(ctx, "2") as ev:
            if not ctx.cacheable:
                ev["status"] = "skipped"
                ev["details"] = {
                    "reason": "only general policy questions are cached "
                    "(no claim, no identifiers, no guardrail flags, no test switches)"
                }
                return False
            assert ctx.product and ctx.wording_version  # noqa: S101 - set in 0b
            key = cache_key(
                ctx.p.tenant_id,
                ctx.p.role,
                ctx.product,
                ctx.wording_version,
                prompt.ref,
                self.s.model_primary,
            )
            ctx.cache_key = key
            look = self.cache.lookup(key, ctx.masked_message)
            ev["details"] = {
                "key": key,
                "score": look.score,
                "threshold": look.threshold,
                "hit": look.hit,
                "partition_size": look.partition_size,
                "engine": self.cache.engine,
            }
            ev["input"] = ctx.masked_message
            if look.hit and look.answer is not None:
                ev["output"] = json.dumps(look.answer)
                ev["details"]["matched_question"] = look.matched_question
                ctx.output = look.answer
                return True
            return False

    def _finish_cached(self, ctx: Ctx) -> None:
        for st_id in ("3", "4", "5", "8", "7"):
            self._skip(ctx, st_id, "served from the semantic cache")
        self._skip(ctx, "8b", "questions are answered directly")
        ctx.run.status = "completed"
        ctx.run.result = {
            "type": "answer",
            "answer": ctx.output,
            "from_cache": True,
            "wording_version": ctx.wording_version,
        }

    def _claim_queries(self, ctx: Ctx) -> list[str]:
        qs = ["inpatient hospitalisation covered expenses", "documents for a claim"]
        if ctx.req.claim_id:
            c = self.store.claims[ctx.req.claim_id]
            qs += [
                f"{c.diagnosis} {c.procedure}",
                f"waiting period {c.disease_group}",
                "room rent and ICU limit proportionate",
                "co-payment",
                "pre-existing diseases waiting",
                "grace period lapse",
                "time limit for reimbursement claims",
                "road ambulance",
            ]
            if c.disease_group == "cataract":
                qs.append("cataract sub-limit per eye")
            if c.disease_group == "maternity":
                qs.append("maternity delivery")
        else:
            qs += [
                "initial waiting period",
                "grace period lapse",
                "room rent limit",
                ctx.masked_message[:300],
            ]
        return qs

    def _stage_3(self, ctx: Ctx) -> None:
        assert ctx.product and ctx.when  # noqa: S101 - set in 0b
        with self._stage(ctx, "3") as ev:
            if ctx.req.kind == "question":
                found = self.retriever.retrieve(ctx.masked_message, ctx.product, ctx.when, k=5)
            else:
                seen: dict[str, Chunk] = {}
                for q in self._claim_queries(ctx):
                    for ch in self.retriever.retrieve(q, ctx.product, ctx.when, k=2):
                        if ch.clause_id not in seen or seen[ch.clause_id].score < ch.score:
                            seen[ch.clause_id] = ch
                found = sorted(seen.values(), key=lambda c: (c.section, c.clause_id))[:12]
            dropped = []
            for ch in found:
                g = self.guardrail.assess(ch.text, "RETRIEVED")
                if g.action == "BLOCK":
                    dropped.append(ch.clause_id)
                else:
                    ctx.chunks.append(ch)
            ev["input"] = ctx.masked_message
            ev["details"] = {
                "engine": self.retriever.engine,
                "filter": kb_filter(ctx.product, ctx.when),
                "chunks": [c.as_dict() for c in ctx.chunks],
                "dropped_by_guardrail": dropped,
                "embedding_model": "local hashed vectors"
                if self.s.run_mode == "MOCK"
                else "amazon.titan-embed-text-v2:0",
            }
            ev["output"] = ", ".join(c.clause_id for c in ctx.chunks)
            if not ctx.chunks:
                ev["status"] = "warn"

    def _case_json(self, ctx: Ctx) -> dict[str, Any]:
        st = self.store
        case: dict[str, Any] = {
            "run_id": ctx.run.run_id,
            "task": ctx.task,
            "product_name": st.product_name(ctx.product or ""),
            "wording_version": ctx.wording_version,
            "date_of_loss": ctx.when.isoformat() if ctx.when else None,
            "retrieved_clause_ids": [c.clause_id for c in ctx.chunks],
            "retrieval_scores": {c.clause_id: c.score for c in ctx.chunks},
            "decision_requested": "claim_decision_request" in ctx.flags,
        }
        if ctx.req.kind == "claim_intake":
            if ctx.req.claim_id:
                c = st.claims[ctx.req.claim_id]
                member = next(
                    m for m in st.customers[c.customer_id].members if m.member_id == c.member_id
                )
                assert ctx.policy is not None  # noqa: S101 - set in 0b
                ctx.facts = rules.facts_for_claim(c, ctx.policy, member, st.as_of)
                case["claim_type"] = c.claim_type
                case["extracted"] = {
                    "patient_ref": ref(c.member_id),
                    "hospital_name": st.hospitals[c.hospital_id].name,
                    "admission_date": c.admission_date.isoformat(),
                    "discharge_date": c.discharge_date.isoformat(),
                    "diagnosis": c.diagnosis,
                    "icd10": c.icd10,
                    "procedure": c.procedure,
                    "bill_total": c.bill_total,
                    "line_item_count": len(c.bill_lines),
                }
            elif ctx.policy is not None and ctx.when is not None:
                ctx.facts = rules.facts_for_new_claim(
                    ctx.policy, ctx.when, [d["doc_type"] for d in ctx.docs]
                )
                case["claim_type"] = "reimbursement"
                case["extracted"] = {}
            case["facts"] = ctx.facts
        return case

    def _stage_4(self, ctx: Ctx) -> None:
        prompt = self.prompts[ctx.task]
        ctx.prompt = prompt
        docs_block = "\n".join(
            f'<document type="{d["doc_type"]}" id="{d["id"]}">\n{d["text"]}\n</document>'
            for d in ctx.docs
        )
        clauses_block = "\n".join(f"[{c.clause_id}] {c.title}: {c.text}" for c in ctx.chunks)
        case = self._case_json(ctx)
        ctx.case = case
        ctx.user_prompt = prompt.render(
            message=ctx.masked_message,
            documents=docs_block,
            clauses=clauses_block,
            case_json=json.dumps(case, indent=1),
        )
        chain = self.gateway.chains[ctx.task]
        with self._stage(ctx, "4") as ev:
            est_in = estimate_tokens(prompt.system + ctx.user_prompt)
            est_out = 900 if ctx.task == "triage_note" else 350
            ev["input"] = f"SYSTEM:\n{prompt.system}\n\nUSER:\n{ctx.user_prompt}"
            details: dict[str, Any] = {
                "prompt": prompt.ref,
                "task": ctx.task,
                "fallback_chain": chain,
                "estimated_tokens_in": est_in,
                "estimated_tokens_out": est_out,
                "estimated_cost_usd": round(estimate_cost(chain[0], est_in, est_out), 6),
                "timeout_s": self.gateway.timeout_s,
                "retry": "full jitter, 2 attempts/model",
                "breakers": {m: self.gateway.breaker(m).state(time.monotonic()) for m in chain},
                "test_switches": bool(ctx.req.switches),
            }
            ev["details"] = details
            try:
                details["preflight"] = self.gateway.preflight(ctx.p.tenant_id, est_in + est_out)
            except (KillSwitchOn, BudgetExceeded) as e:
                ev["status"] = "blocked"
                details["preflight_error"] = str(e)
                raise Stop(
                    "blocked",
                    {
                        "type": "refusal",
                        "message": "The assistant is paused (kill switch or daily token "
                        "budget). Please try later.",
                    },
                ) from e
            if ctx.run.requested_mode == "DRY_RUN":
                ev["status"] = "ok"
                ctx.run.result = {
                    "type": "dry_run",
                    "model": chain[0],
                    "prompt_ref": prompt.ref,
                    "system": prompt.system,
                    "user": ctx.user_prompt,
                    "estimated_tokens_in": est_in,
                    "estimated_tokens_out": est_out,
                    "estimated_cost_usd": details["estimated_cost_usd"],
                    "retrieved": [c.clause_id for c in ctx.chunks],
                    "message": "DRY_RUN: stopped before the LLM. Nothing was sent to a model.",
                }
        if ctx.run.requested_mode == "DRY_RUN":
            for st_id in ("5", "8", "7", "8b"):
                self._skip(ctx, st_id, "DRY_RUN stops before the LLM")
            raise Stop("completed", ctx.run.result or {})

    def _stage_5(self, ctx: Ctx) -> None:
        assert ctx.prompt is not None  # noqa: S101 - set in 4
        with self._stage(ctx, "5") as ev:
            try:
                res = self.gateway.call(
                    ctx.task,
                    ctx.p.tenant_id,
                    ctx.prompt.system,
                    ctx.user_prompt,
                    json_schema(ctx.task),
                    switches=ctx.req.switches,
                )
            except AllModelsFailed as e:
                ev["status"] = "failed"
                ev["details"] = {"attempts": e.attempts}
                item = self._to_human(ctx, "all models failed")
                raise Stop(
                    "needs_human",
                    {"type": "safe_message", "message": SAFE_MESSAGE, "review_item_id": item},
                ) from e
            except (KillSwitchOn, BudgetExceeded) as e:
                ev["status"] = "blocked"
                raise Stop("blocked", {"type": "refusal", "message": str(e)}) from e
            ctx.model_text = tokenize(res.response.text, self.vault).text
            ctx.model_id = res.model_id
            ev.update(
                tokens_in=res.response.tokens_in,
                tokens_out=res.response.tokens_out,
                cost_usd=res.cost_usd,
                output=ctx.model_text,
            )
            ev["details"] = {
                "model": res.model_id,
                "client": self.gateway.client.name,
                "fallback_used": res.fallback_used,
                "attempts": res.attempts,
                "breakers": res.breaker_states,
                "cost_is": "estimated (placeholder prices)",
            }
            if res.fallback_used:
                ev["status"] = "warn"

    def _stage_8(self, ctx: Ctx) -> None:
        with self._stage(ctx, "8") as ev:
            ids = [c.clause_id for c in ctx.chunks]
            first = validate_output(ctx.task, ctx.model_text, ids, ctx.wording_version)
            details: dict[str, Any] = {
                "first_attempt": {"ok": first.ok, "errors": first.errors, "checks": first.checks},
                "repair_attempted": False,
            }
            ev["details"] = details
            outcome = first
            if not first.ok:
                details["repair_attempted"] = True
                repair = self.prompts["repair"]
                user = repair.render(
                    errors="\n".join(f"- {e}" for e in first.errors),
                    previous=ctx.model_text[:4000],
                    original=ctx.user_prompt,
                )
                try:
                    res = self.gateway.call(
                        "repair", ctx.p.tenant_id, repair.system, user, json_schema(ctx.task)
                    )
                    text = tokenize(res.response.text, self.vault).text
                    ev.update(
                        tokens_in=res.response.tokens_in,
                        tokens_out=res.response.tokens_out,
                        cost_usd=res.cost_usd,
                    )
                    outcome = validate_output(ctx.task, text, ids, ctx.wording_version)
                    details["repair"] = {
                        "model": res.model_id,
                        "ok": outcome.ok,
                        "errors": outcome.errors,
                        "checks": outcome.checks,
                    }
                except (AllModelsFailed, KillSwitchOn, BudgetExceeded) as e:
                    details["repair"] = {"ok": False, "errors": [type(e).__name__]}
                    outcome = first
            if outcome.ok and outcome.parsed is not None:
                g = self.guardrail.assess(json.dumps(outcome.parsed), "OUTPUT")
                details["output_guardrail"] = g.as_dict()
                if g.action == "BLOCK":
                    outcome.ok = False
            if not outcome.ok:
                ev["status"] = "failed"
                item = self._to_human(ctx, "output failed validation after one repair")
                raise Stop(
                    "needs_human",
                    {"type": "safe_message", "message": SAFE_MESSAGE, "review_item_id": item},
                )
            ctx.output = outcome.parsed
            ev["output"] = json.dumps(ctx.output, indent=1)
            if details["repair_attempted"]:
                ev["status"] = "warn"

    def _stage_7(self, ctx: Ctx) -> None:
        assert ctx.output is not None  # noqa: S101 - set in 8
        with self._stage(ctx, "7") as ev:
            extra = [json.dumps(ctx.case)] if ctx.case else []
            extra += [d["text"] for d in ctx.docs]
            result = evaluators.evaluate(
                ctx.task,
                ctx.output,
                [c.as_dict() for c in ctx.chunks],
                ctx.wording_version,
                expected_missing=ctx.facts.get("missing_documents") if ctx.facts else None,
                extra_sources=extra,
            )
            ev["details"] = result
            if not result["passed"]:
                ev["status"] = "warn"

    def _stage_8b(self, ctx: Ctx) -> None:
        assert ctx.output is not None  # noqa: S101 - set in 8
        if ctx.req.kind == "question":
            self._skip(ctx, "8b", "questions are answered directly; claims go to an adjuster")
            if ctx.cacheable and ctx.cache_key:
                self.cache.put(ctx.cache_key, ctx.masked_message, ctx.output)
            ctx.run.status = "completed"
            ctx.run.result = {
                "type": "answer",
                "answer": ctx.output,
                "from_cache": False,
                "wording_version": ctx.wording_version,
                "model": ctx.model_id,
            }
            return
        with self._stage(ctx, "8b") as ev:
            item = self._to_human(ctx, "triage draft", ctx.output)
            ev["details"] = {
                "review_item_id": item,
                "queue": "adjuster queue",
                "audit_log": "append-only, hash-chained",
                "decision_by": "human adjuster only",
            }
        ctx.run.status = "completed"
        ctx.run.result = {
            "type": "triage_note",
            "note": ctx.output,
            "review_item_id": item,
            "wording_version": ctx.wording_version,
            "model": ctx.model_id,
            "facts": ctx.facts,
        }

    def _stage_6(self, ctx: Ctx) -> None:
        trace_id = ctx.run.trace_id or ""
        wall = time.time()
        spans = spans_for_trace(trace_id)
        self.runs.append(
            ctx.run,
            StageEvent(
                stage="6",
                name=STAGE_NAMES["6"],
                status="ok",
                started_at=wall,
                duration_ms=0.0,
                details={
                    "trace_id": trace_id,
                    "spans": len(spans),
                    "exporter": self.s.otel_exporter
                    if self.s.run_mode == "MOCK"
                    else "otlp -> ADOT -> X-Ray/CloudWatch",
                    "langfuse": "enabled" if self.s.enable_langfuse else "disabled",
                    "span_tree": spans[:20],
                },
            ),
        )

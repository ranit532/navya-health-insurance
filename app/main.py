"""FastAPI app. Every route needs a valid token except GET /health, which reveals nothing.

No `from __future__ import annotations` here: FastAPI must resolve the route annotations
(including the local `P` alias) at definition time.

Run locally:  uv run uvicorn app.main:app --port 8000   (RUN_MODE=MOCK by default)
"""

import json
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import scenarios as sc
from app import telemetry
from app.config import Settings, get_settings
from app.datastore import DataStore, get_store, mask_tail
from app.pipeline.cache import InMemorySemanticCache
from app.pipeline.documents import UploadRejected, UploadStore
from app.pipeline.events import RunRecord, RunStore
from app.pipeline.gateway import ModelGateway
from app.pipeline.guardrails import Guardrail, LocalGuardrail
from app.pipeline.models import MockModelClient, ModelClient
from app.pipeline.orchestrator import Pipeline, RunRequest
from app.pipeline.prompts import active_prompts
from app.pipeline.retriever import LocalRetriever, Retriever
from app.pipeline.tokenizer import TokenVault, tokenize
from app.review.queue import AuditLog, ReviewQueue
from app.security.access import (
    Forbidden,
    can_view_claim,
    can_view_customer,
    can_view_document,
    can_view_policy,
    can_view_run,
    ensure,
    require_role,
)
from app.security.auth import (
    AuthError,
    Principal,
    issue_local_token,
    verify_cognito_token,
    verify_local_token,
)
from app.security.ratelimit import RateLimiter


# ---------------------------------------------------------------- request bodies (strict)
class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DevLogin(_Body):
    user_id: str = Field(max_length=64, pattern=r"^[a-z0-9:_-]+$")


class RunCreate(_Body):
    kind: Literal["claim_intake", "question"]
    message: str = Field(min_length=1, max_length=4000)
    mode: Literal["DRY_RUN", "LIVE"] = "LIVE"
    policy_id: str | None = Field(default=None, pattern=r"^P\d{4}$")
    claim_id: str | None = Field(default=None, pattern=r"^CL\d{5}$")
    document_ids: list[Annotated[str, Field(pattern=r"^D\d{4}$")]] = Field(
        default_factory=list, max_length=10
    )
    upload_ids: list[Annotated[str, Field(pattern=r"^up_[0-9a-f]{12}$")]] = Field(
        default_factory=list, max_length=5
    )
    date_of_loss: date | None = None
    product_code: Literal["ARO", "FAM", "SEN"] | None = None


class Decision(_Body):
    action: Literal["accept", "correct", "return"]
    note: str = Field(min_length=1, max_length=1000)
    corrected_text: str | None = Field(default=None, max_length=4000)


class KillSwitch(_Body):
    on: bool


# ---------------------------------------------------------------- wiring
@dataclass
class Services:
    settings: Settings
    store: DataStore
    runs: RunStore
    vault: TokenVault
    cache: InMemorySemanticCache
    gateway: ModelGateway
    review: ReviewQueue
    audit: AuditLog
    uploads: UploadStore
    limiter: RateLimiter
    pipeline: Pipeline
    started: float


def build_services(settings: Settings) -> Services:
    store = get_store(settings.data_dir)
    vault = TokenVault(settings.token_ttl_s)
    cache = InMemorySemanticCache(settings.cache_threshold)
    guardrail: Guardrail
    retriever: Retriever
    client: ModelClient
    if settings.run_mode == "AWS":  # pragma: no cover - Phase 3/4
        from app.pipeline.guardrails import BedrockGuardrail
        from app.pipeline.models import BedrockConverseClient
        from app.pipeline.retriever import BedrockKbRetriever

        guardrail = BedrockGuardrail(
            settings.guardrail_id, settings.guardrail_version, settings.region
        )
        retriever = BedrockKbRetriever(settings.knowledge_base_id, settings.region)
        client = BedrockConverseClient(settings.region, settings.model_timeout_s)
    else:
        guardrail = LocalGuardrail()
        retriever = LocalRetriever(list(store.clauses.values()))
        client = MockModelClient()
    p, c, h = settings.model_primary, settings.model_challenger, settings.model_cheap
    gateway = ModelGateway(
        client,
        chains={
            "triage_note": [p, c],
            "coverage_qa": [p, c],
            "extraction": [h, p],
            "repair": [h, p],
        },
        tenant_daily_budget=settings.tenant_daily_token_budget,
        timeout_s=settings.model_timeout_s,
        backoff_base_s=0.02 if settings.run_mode == "MOCK" else 0.2,
        kill_switch=settings.kill_switch,
    )
    audit = AuditLog()
    review = ReviewQueue(audit)
    uploads = UploadStore(settings.max_upload_bytes)
    runs = RunStore()
    pipeline = Pipeline(
        settings,
        store,
        runs,
        guardrail,
        vault,
        cache,
        retriever,
        gateway,
        active_prompts(settings.prompts_dir),
        review,
        uploads,
    )
    return Services(
        settings,
        store,
        runs,
        vault,
        cache,
        gateway,
        review,
        audit,
        uploads,
        RateLimiter(),
        pipeline,
        time.time(),
    )


def demo_users(store: DataStore) -> list[dict[str, Any]]:
    """MOCK-only demo identities: claimants with interesting claims, one adjuster per tenant,
    admin."""
    users: list[dict[str, Any]] = []
    picked: set[str] = set()
    for tenant in store.tenants:
        claims = [c for c in store.claims.values() if c.tenant_id == tenant]
        for c in claims:
            if c.customer_id not in picked and store.documents_for_claim(c.claim_id):
                picked.add(c.customer_id)
                cust = store.customers[c.customer_id]
                users.append(
                    {
                        "user_id": f"claimant-{c.customer_id.lower()}",
                        "role": "claimant",
                        "tenant_id": tenant,
                        "customer_id": c.customer_id,
                        "label": f"{cust.name} (claimant, {tenant})",
                    }
                )
                if sum(1 for u in users if u["tenant_id"] == tenant) >= 2:
                    break
        users.append(
            {
                "user_id": f"adjuster-{tenant}",
                "role": "adjuster",
                "tenant_id": tenant,
                "customer_id": None,
                "label": f"Adjuster ({store.tenants[tenant].name})",
            }
        )
    users.append(
        {
            "user_id": "admin",
            "role": "admin",
            "tenant_id": "t-retail",
            "customer_id": None,
            "label": "Admin (all tenants)",
        }
    )
    return users


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    telemetry.setup(settings.otel_exporter)
    svc = build_services(settings)
    docs_on = settings.run_mode == "MOCK" and settings.env != "prod"
    app = FastAPI(
        title="Navya Health Insurance API",
        version="0.2.0",
        docs_url="/api/docs" if docs_on else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs_on else None,
    )
    app.state.svc = svc
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        return response

    # ---- generic errors: no stack traces, no resource names
    @app.exception_handler(StarletteHTTPException)
    async def http_err(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        msg = {
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not found",
            413: "Too large",
            429: "Too many requests",
        }.get(exc.status_code, "Request failed")
        return JSONResponse({"error": msg}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def val_err(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = sorted({".".join(str(x) for x in e["loc"][1:]) for e in exc.errors()})
        return JSONResponse({"error": "Invalid request", "fields": fields[:10]}, status_code=422)

    @app.exception_handler(Forbidden)
    async def forbidden(_: Request, exc: Forbidden) -> JSONResponse:
        if str(exc) == "role":
            return JSONResponse({"error": "Forbidden"}, status_code=403)
        return JSONResponse({"error": "Not found"}, status_code=404)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse({"error": "Internal error"}, status_code=500)

    # ---- dependencies
    def principal(authorization: Annotated[str | None, Header()] = None) -> Principal:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401)
        token = authorization[7:]
        try:
            if settings.run_mode == "MOCK":
                p = verify_local_token(token)
            else:  # pragma: no cover - Phase 3
                p = verify_cognito_token(token, settings.cognito_issuer, settings.cognito_audience)
        except AuthError as e:
            raise HTTPException(401) from e
        if not svc.limiter.allow(p.sub, "requests", settings.requests_per_minute, 60):
            raise HTTPException(429)
        return p

    P = Annotated[Principal, Depends(principal)]

    def run_view(run: RunRecord, p: Principal) -> dict[str, Any]:
        ensure(can_view_run(p, run.owner_sub, run.owner_tenant))
        return run.as_dict()

    # ---------------------------------------------------------------- routes
    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/auth/dev-users")
    def dev_users() -> list[dict[str, Any]]:
        if not settings.dev_login_enabled:
            raise HTTPException(404)
        return [{k: u[k] for k in ("user_id", "role", "label")} for u in demo_users(svc.store)]

    @app.post("/api/auth/dev-login")
    def dev_login(body: DevLogin) -> dict[str, Any]:
        if not settings.dev_login_enabled:
            raise HTTPException(404)
        u = next((x for x in demo_users(svc.store) if x["user_id"] == body.user_id), None)
        if u is None:
            raise HTTPException(401)
        token = issue_local_token(
            sub=f"demo:{u['user_id']}",
            role=u["role"],
            tenant_id=u["tenant_id"],
            customer_id=u["customer_id"],
            display_name=u["label"],
        )
        return {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": 1800,
            "warning": "MOCK dev login. Disabled outside MOCK and in prod.",
        }

    @app.get("/api/me")
    def me(p: P) -> dict[str, Any]:
        return {
            "sub": p.sub,
            "role": p.role,
            "tenant_id": p.tenant_id,
            "customer_id": p.customer_id,
            "mfa": p.mfa,
            "name": p.display_name,
            "expires_at": p.expires_at,
        }

    @app.get("/api/system/status")
    def status(p: P) -> dict[str, Any]:
        today = datetime.now(UTC).date()
        todays = [
            r
            for r in svc.runs.all()
            if datetime.fromtimestamp(r.created_at, UTC).date() == today
            and can_view_run(p, r.owner_sub, r.owner_tenant)
        ]
        return {
            "running": True,
            "backend": settings.run_mode,
            "env": settings.env,
            "region": settings.region if settings.run_mode == "AWS" else "local laptop",
            "auto_stop_at": None,
            "time_left_s": None,
            "kill_switch": svc.gateway.kill_switch,
            "uptime_s": int(time.time() - svc.started),
            "today": {
                "runs": len(todays),
                "tokens": int(sum(r.totals["tokens_in"] + r.totals["tokens_out"] for r in todays)),
                "cost_usd": round(sum(r.totals["cost_usd"] for r in todays), 6),
            },
            "tenant_tokens_used_today": svc.gateway.used_today(p.tenant_id),
            "tenant_daily_budget": svc.gateway.budget,
            "cache": svc.cache.stats(),
            "models": {
                "primary": settings.model_primary,
                "challenger": settings.model_challenger,
                "cheap": settings.model_cheap,
            },
            "test_switches_allowed": settings.allow_test_switches,
            "aws_cost": "none (MOCK)" if settings.run_mode == "MOCK" else "see status.sh",
        }

    @app.post("/api/system/kill-switch")
    def kill(body: KillSwitch, p: P) -> dict[str, bool]:
        require_role(p, "admin")
        svc.gateway.kill_switch = body.on
        svc.audit.append(p.sub, "kill_switch", "system", {"on": body.on})
        return {"kill_switch": body.on}

    # ---- data explorer (masked views; access checked per object)
    def cust_view(cid: str) -> dict[str, Any]:
        c = svc.store.customers[cid]
        return {
            "customer_id": c.customer_id,
            "tenant_id": c.tenant_id,
            "name": c.name,
            "gender": c.gender,
            "dob": c.dob.isoformat(),
            "city": c.city,
            "state": c.state,
            "aadhaar_masked": mask_tail(c.aadhaar),
            "pan_masked": mask_tail(c.pan, 2),
            "phone_masked": mask_tail(c.phone.replace("+91", ""), 3),
            "members": [
                {
                    "member_id": m.member_id,
                    "name": m.name,
                    "relationship": m.relationship,
                    "gender": m.gender,
                    "dob": m.dob.isoformat(),
                }
                for m in c.members
            ],
        }

    def pol_view(pid: str) -> dict[str, Any]:
        pol = svc.store.policies[pid]
        d = pol.model_dump(mode="json")
        d["policy_no_masked"] = pol.policy_no[:13] + mask_tail(pol.policy_no[13:], 3)
        del d["policy_no"]
        d["product_name"] = svc.store.product_name(pol.product_code)
        return d

    def claim_view(cid: str, p: Principal, full: bool = False) -> dict[str, Any]:
        c = svc.store.claims[cid]
        d = c.model_dump(mode="json")
        d["hospital"] = svc.store.hospitals[c.hospital_id].name
        d["product_code"] = svc.store.policies[c.policy_id].product_code
        d["flags"] = [f.value for f in svc.store.truths[cid].flags] if p.role != "claimant" else []
        d["narrative"] = tokenize(c.narrative, svc.vault).text  # masked: no raw policy number
        if not full:
            for k in ("bill_lines", "narrative"):
                d.pop(k, None)
        else:
            d["documents"] = [
                {
                    "document_id": doc.document_id,
                    "doc_type": doc.doc_type.value,
                    "noisy_scan": doc.noisy_scan,
                    "hidden_instruction": doc.hidden_instruction and p.role != "claimant",
                }
                for doc in svc.store.documents_for_claim(cid)
            ]
            if p.role == "admin":
                d["eval_truth"] = svc.store.truths[cid].model_dump(mode="json")
        return d

    def page(items: list[Any], offset: int, limit: int) -> dict[str, Any]:
        return {
            "total": len(items),
            "offset": offset,
            "limit": limit,
            "items": items[offset : offset + limit],
        }

    @app.get("/api/customers")
    def customers(
        p: P,
        q: Annotated[str, Query(max_length=60)] = "",
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> dict[str, Any]:
        ids = [cid for cid in svc.store.customers if can_view_customer(p, svc.store, cid)]
        ql = q.lower()
        ids = [
            cid
            for cid in ids
            if not ql
            or ql in cid.lower()
            or ql in svc.store.customers[cid].name.lower()
            or ql in svc.store.customers[cid].city.lower()
        ]
        return page([cust_view(c) for c in ids], offset, limit)

    @app.get("/api/customers/{customer_id}")
    def customer(customer_id: str, p: P) -> dict[str, Any]:
        ensure(can_view_customer(p, svc.store, customer_id))
        view = cust_view(customer_id)
        view["policies"] = [
            pol_view(x.policy_id) for x in svc.store.policies_for_customer(customer_id)
        ]
        return view

    @app.get("/api/policies")
    def policies(
        p: P,
        q: Annotated[str, Query(max_length=60)] = "",
        product: Annotated[str, Query(max_length=3)] = "",
        status: Annotated[str, Query(max_length=12)] = "",
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> dict[str, Any]:
        out = []
        for pid, pol in svc.store.policies.items():
            if not can_view_policy(p, svc.store, pid):
                continue
            if product and pol.product_code != product:
                continue
            if status and pol.status != status:
                continue
            if q and q.lower() not in (pid + pol.customer_id).lower():
                continue
            out.append(pol_view(pid))
        return page(out, offset, limit)

    @app.get("/api/policies/{policy_id}")
    def policy(policy_id: str, p: P) -> dict[str, Any]:
        ensure(can_view_policy(p, svc.store, policy_id))
        return pol_view(policy_id)

    @app.get("/api/claims")
    def claims(
        p: P,
        q: Annotated[str, Query(max_length=60)] = "",
        status: Annotated[str, Query(max_length=24)] = "",
        flag: Annotated[str, Query(max_length=32)] = "",
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> dict[str, Any]:
        out = []
        for cid, c in svc.store.claims.items():
            if not can_view_claim(p, svc.store, cid):
                continue
            if status and c.status != status:
                continue
            if flag and (
                p.role == "claimant" or flag not in [f.value for f in svc.store.truths[cid].flags]
            ):
                continue
            if q and q.lower() not in (cid + c.customer_id + c.diagnosis).lower():
                continue
            out.append(claim_view(cid, p))
        return page(out, offset, limit)

    @app.get("/api/claims/{claim_id}")
    def claim(claim_id: str, p: P) -> dict[str, Any]:
        ensure(can_view_claim(p, svc.store, claim_id))
        return claim_view(claim_id, p, full=True)

    @app.get("/api/documents/{document_id}/file")
    def document_file(document_id: str, p: P) -> Response:
        ensure(can_view_document(p, svc.store, document_id))
        d = svc.store.documents[document_id]
        data = (svc.store.root / d.path).read_bytes()
        return Response(
            data,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{d.doc_type.value}.pdf"',
                "Content-Security-Policy": "sandbox; default-src 'none'",
            },
        )

    @app.get("/api/products")
    def products(p: P) -> list[dict[str, Any]]:
        return [
            {
                "product_code": pr.product_code,
                "name": pr.name,
                "kind": pr.kind,
                "versions": [
                    {
                        "version": v.version,
                        "effective_from": v.effective_from.isoformat(),
                        "effective_to": v.effective_to.isoformat(),
                        "clauses": len(v.clauses),
                    }
                    for v in pr.versions
                ],
            }
            for pr in svc.store.products.values()
        ]

    @app.get("/api/clauses/{clause_id}")
    def clause(clause_id: str, p: P) -> dict[str, Any]:
        c = svc.store.clauses.get(clause_id)
        if c is None:
            raise HTTPException(404)
        return c.model_dump(mode="json")

    @app.get("/api/products/{code}/versions/{version}")
    def wording(code: str, version: str, p: P) -> dict[str, Any]:
        pr = svc.store.products.get(code)
        v = next((x for x in pr.versions if x.version == version), None) if pr else None
        if v is None:
            raise HTTPException(404)
        return v.model_dump(mode="json")

    # ---- uploads (MOCK stand-in for presigned upload + quarantine)
    @app.post("/api/uploads", response_model=None)
    async def upload(
        p: P, doc_type: Annotated[str, Form(max_length=32)], file: Annotated[UploadFile, File()]
    ) -> dict[str, Any] | JSONResponse:
        if not svc.limiter.allow(p.sub, "uploads", settings.uploads_per_hour, 3600):
            raise HTTPException(429)
        data = await file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(413)
        try:
            up = svc.uploads.accept(
                data, file.filename or "upload.pdf", doc_type, p.sub, p.tenant_id, p.customer_id
            )
        except UploadRejected as e:
            return JSONResponse({"error": "Upload rejected", "reason": str(e)}, status_code=400)
        return {
            "upload_id": up.upload_id,
            "status": up.status,
            "pages": up.pages,
            "doc_type": up.doc_type,
        }

    # ---- runs
    def _launch(bg: BackgroundTasks, p: Principal, req: RunRequest) -> RunRecord:
        run = svc.pipeline.create_run(p, req)
        bg.add_task(svc.pipeline.execute, run, p, req)
        return run

    @app.post("/api/runs", status_code=202)
    def create_run(body: RunCreate, p: P, bg: BackgroundTasks) -> dict[str, Any]:
        if not svc.limiter.allow(p.sub, "runs", settings.runs_per_minute, 60):
            raise HTTPException(429)
        if body.claim_id:
            ensure(can_view_claim(p, svc.store, body.claim_id))
        if body.policy_id:
            ensure(can_view_policy(p, svc.store, body.policy_id))
        for did in body.document_ids:
            ensure(can_view_document(p, svc.store, did))
        req = RunRequest(
            kind=body.kind,
            message=body.message,
            requested_mode=body.mode,
            policy_id=body.policy_id,
            claim_id=body.claim_id,
            document_ids=body.document_ids,
            upload_ids=body.upload_ids,
            date_of_loss=body.date_of_loss,
            product_code=body.product_code,
        )
        run = _launch(bg, p, req)
        return {"run_id": run.run_id, "mode": run.mode, "status": run.status}

    @app.get("/api/runs")
    def list_runs(p: P, limit: Annotated[int, Query(ge=1, le=100)] = 30) -> list[dict[str, Any]]:
        return [
            r.summary() for r in svc.runs.all() if can_view_run(p, r.owner_sub, r.owner_tenant)
        ][:limit]

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str, p: P) -> dict[str, Any]:
        run = svc.runs.get(run_id)
        if run is None:
            raise HTTPException(404)
        return run_view(run, p)

    # ---- test lab
    @app.get("/api/scenarios")
    def list_scenarios(p: P) -> list[dict[str, Any]]:
        require_role(p, "adjuster", "admin")
        return [
            {**s.__dict__, "available": settings.allow_test_switches or not s.needs_switches}
            for s in sc.SCENARIOS
        ]

    def _run_scenario(
        sid: str, actor: Principal, reqs: list[RunRequest], visible: RunRecord, raw: list[str]
    ) -> None:
        for req in reqs[:-1]:  # warm-up runs (e.g. fill the cache)
            svc.pipeline.execute(svc.pipeline.create_run(actor, req), actor, req)
        svc.pipeline.execute(visible, actor, reqs[-1])
        checks = sc.check(sid, visible, svc.store, raw, settings.model_primary)
        if visible.scenario is not None:
            visible.scenario.update(checks=checks, passed=all(c["pass"] for c in checks))

    @app.post("/api/scenarios/{scenario_id}/run", status_code=202)
    def run_scenario(scenario_id: str, p: P, bg: BackgroundTasks) -> dict[str, Any]:
        require_role(p, "adjuster", "admin")
        meta = sc.BY_ID.get(scenario_id)
        if meta is None:
            raise HTTPException(404)
        if meta.needs_switches and not settings.allow_test_switches:
            raise HTTPException(403)
        try:
            actor, reqs = sc.build(scenario_id, svc.store, p, settings.model_primary)
        except LookupError as e:
            raise HTTPException(404) from e
        raw: list[str] = []
        if actor.customer_id:
            cust = svc.store.customers[actor.customer_id]
            raw = [cust.aadhaar, cust.pan] + [
                x.policy_no for x in svc.store.policies_for_customer(cust.customer_id)
            ]
        visible = svc.pipeline.create_run(
            p,
            reqs[-1],
            scenario={
                "id": scenario_id,
                "title": meta.title,
                "expectations": meta.expectations,
                "checks": None,
                "passed": None,
            },
        )
        bg.add_task(_run_scenario, scenario_id, actor, reqs, visible, raw)
        return {"run_id": visible.run_id, "mode": visible.mode}

    # ---- human review
    @app.get("/api/review/queue")
    def queue(p: P, status: Annotated[str, Query(max_length=12)] = "") -> list[dict[str, Any]]:
        require_role(p, "adjuster", "admin")
        return [
            i.as_dict()
            for i in svc.review.list()
            if (p.is_admin or i.tenant_id == p.tenant_id) and (not status or i.status == status)
        ]

    @app.get("/api/review/{item_id}")
    def review_item(item_id: str, p: P) -> dict[str, Any]:
        require_role(p, "adjuster", "admin")
        item = svc.review.get(item_id)
        ensure(item is not None and (p.is_admin or item.tenant_id == p.tenant_id))
        assert item is not None  # noqa: S101 - ensured above
        return {**item.as_dict(), "audit": [e.as_dict() for e in svc.audit.entries(item_id)]}

    @app.post("/api/review/{item_id}/decision", response_model=None)
    def decide(item_id: str, body: Decision, p: P) -> dict[str, Any] | JSONResponse:
        require_role(p, "adjuster", "admin")
        item = svc.review.get(item_id)
        ensure(item is not None and (p.is_admin or item.tenant_id == p.tenant_id))
        if body.action == "correct" and not body.corrected_text:
            raise HTTPException(422)
        try:
            item = svc.review.decide(item_id, p.sub, body.action, body.note, body.corrected_text)
        except ValueError:
            return JSONResponse({"error": "Already decided"}, status_code=409)
        return item.as_dict()

    @app.get("/api/audit")
    def audit(p: P) -> dict[str, Any]:
        require_role(p, "admin")
        return {
            "verified": svc.audit.verify(),
            "entries": [e.as_dict() for e in svc.audit.entries()][-200:],
        }

    # ---- evaluations
    @app.get("/api/evals/latest")
    def evals_latest(p: P) -> dict[str, Any]:
        d = settings.evals_dir
        latest = d / "latest.json"
        history = sorted((d / "history").glob("*.json")) if (d / "history").exists() else []
        if not latest.exists():
            return {"latest": None, "previous": None, "history": []}
        cur = json.loads(latest.read_text())
        prev = None
        older = [h for h in history if h.name != f"{cur.get('run_id')}.json"]
        if older:
            prev = json.loads(older[-1].read_text())
        return {
            "latest": cur,
            "previous": prev,
            "history": [{"run_id": h.stem} for h in history[-20:]],
        }

    @app.post("/api/evals/run", status_code=202)
    def evals_run(p: P, bg: BackgroundTasks, smoke: bool = True) -> dict[str, Any]:
        require_role(p, "admin")
        from evals.run_evals import run_all

        bg.add_task(run_all, smoke, settings.evals_dir)
        return {"started": True, "smoke": smoke}

    return app


app = create_app()

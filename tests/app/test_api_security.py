"""API security: authentication, object-level access (IDOR), roles, headers, CORS, errors."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.security import auth
from tests.app.conftest import pick

Login = Callable[[str], dict[str, str]]


def test_health_reveals_nothing(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "path",
    [
        "/api/me",
        "/api/customers",
        "/api/claims",
        "/api/runs",
        "/api/system/status",
        "/api/products",
        "/api/review/queue",
    ],
)
def test_every_route_needs_a_token(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer nope"}).status_code == 401


def test_forged_and_expired_tokens_rejected(client: TestClient) -> None:
    forged = jwt.encode(
        {
            "sub": "x",
            "custom:role": "admin",
            "custom:tenant_id": "t-retail",
            "iss": auth.LOCAL_ISSUER,
            "aud": auth.LOCAL_AUDIENCE,
            "iat": 1,
            "exp": 4102444800,
            "amr": ["mfa"],
        },
        "wrong-key-wrong-key-wrong-key-32b",
        algorithm="HS256",
    )
    assert client.get("/api/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    expired = auth.issue_local_token("x", "admin", "t-retail", None, "x", ttl_s=-10)
    assert client.get("/api/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_staff_token_without_mfa_rejected() -> None:
    tok = jwt.encode(
        {
            "sub": "x",
            "custom:role": "adjuster",
            "custom:tenant_id": "t-retail",
            "iss": auth.LOCAL_ISSUER,
            "aud": auth.LOCAL_AUDIENCE,
            "iat": 1,
            "exp": 4102444800,
            "amr": ["pwd"],
        },
        auth._LOCAL_KEY,
        algorithm="HS256",
    )
    with pytest.raises(auth.AuthError):
        auth.verify_local_token(tok)


def test_identity_comes_from_token_not_body(
    client: TestClient, users: list[dict[str, Any]], login: Login
) -> None:
    u = pick(users, "claimant")
    r = client.post(
        "/api/runs",
        headers=login(u["user_id"]),
        json={"kind": "question", "message": "hi", "tenant_id": "t-other", "role": "admin"},
    )
    assert r.status_code == 422  # unknown fields are rejected, never trusted


def test_claimant_cannot_open_another_customers_records(
    client: TestClient, users: list[dict[str, Any]], login: Login
) -> None:
    u = pick(users, "claimant")
    h = login(u["user_id"])
    store = client.app.state.svc.store  # type: ignore[attr-defined]
    mine = u["customer_id"]
    other_claim = next(c for c in store.claims.values() if c.customer_id != mine)
    other_policy = next(p for p in store.policies.values() if p.customer_id != mine)
    other_doc = next(
        d for d in store.documents.values() if store.claims[d.claim_id].customer_id != mine
    )
    assert client.get(f"/api/claims/{other_claim.claim_id}", headers=h).status_code == 404
    assert client.get(f"/api/policies/{other_policy.policy_id}", headers=h).status_code == 404
    assert client.get(f"/api/customers/{other_claim.customer_id}", headers=h).status_code == 404
    assert client.get(f"/api/documents/{other_doc.document_id}/file", headers=h).status_code == 404
    r = client.post(
        "/api/runs",
        headers=h,
        json={"kind": "claim_intake", "message": "x", "claim_id": other_claim.claim_id},
    )
    assert r.status_code == 404
    # own records are visible
    own = next(c for c in store.claims.values() if c.customer_id == mine)
    assert client.get(f"/api/claims/{own.claim_id}", headers=h).status_code == 200
    listed = client.get("/api/claims?limit=100", headers=h).json()
    assert listed["total"] >= 1
    assert all(c["customer_id"] == mine for c in listed["items"])


def test_adjuster_limited_to_own_tenant(
    client: TestClient, users: list[dict[str, Any]], login: Login
) -> None:
    u = pick(users, "adjuster", "t-retail")
    h = login(u["user_id"])
    store = client.app.state.svc.store  # type: ignore[attr-defined]
    other = next(c for c in store.claims.values() if c.tenant_id != "t-retail")
    assert client.get(f"/api/claims/{other.claim_id}", headers=h).status_code == 404
    items = client.get("/api/claims?limit=100", headers=h).json()["items"]
    assert items and all(c["tenant_id"] == "t-retail" for c in items)


def test_roles_enforced_in_api(
    client: TestClient, users: list[dict[str, Any]], login: Login
) -> None:
    claimant = login(pick(users, "claimant")["user_id"])
    adjuster = login(pick(users, "adjuster")["user_id"])
    assert client.get("/api/review/queue", headers=claimant).status_code == 403
    assert client.get("/api/scenarios", headers=claimant).status_code == 403
    assert client.get("/api/audit", headers=adjuster).status_code == 403
    assert (
        client.post("/api/system/kill-switch", headers=adjuster, json={"on": True}).status_code
        == 403
    )


def test_identifiers_are_masked_in_data_views(
    client: TestClient, users: list[dict[str, Any]], login: Login
) -> None:
    h = login("admin")
    store = client.app.state.svc.store  # type: ignore[attr-defined]
    c = next(iter(store.customers.values()))
    body = client.get(f"/api/customers/{c.customer_id}", headers=h).text
    assert c.aadhaar not in body and c.pan not in body
    for pol in store.policies_for_customer(c.customer_id):
        assert pol.policy_no not in body


def test_security_headers_and_generic_errors(client: TestClient, login: Login) -> None:
    r = client.get("/api/claims/CL99999", headers=login("admin"))
    assert r.status_code == 404 and r.json() == {"error": "Not found"}
    for k in (
        "X-Content-Type-Options",
        "Referrer-Policy",
        "X-Frame-Options",
        "Content-Security-Policy",
        "Strict-Transport-Security",
    ):
        assert k in r.headers
    bad = client.post("/api/runs", headers=login("admin"), json={"kind": "nope"})
    assert bad.status_code == 422 and "Traceback" not in bad.text


def test_cors_allow_list_only(client: TestClient) -> None:
    ok = client.options(
        "/api/me",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    evil = client.options(
        "/api/me",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in evil.headers


def test_cors_wildcard_refused() -> None:
    with pytest.raises(ValueError):
        Settings(cors_origins=["*"])


def test_prod_disables_dev_login_docs_and_test_switches(settings: Settings) -> None:
    s = Settings(
        run_mode="MOCK", env="prod", data_dir=settings.data_dir, evals_dir=settings.evals_dir
    )
    assert s.allow_test_switches is False and s.dev_login_enabled is False
    c = TestClient(create_app(s))
    assert c.get("/api/auth/dev-users").status_code == 404
    assert c.post("/api/auth/dev-login", json={"user_id": "admin"}).status_code == 404
    assert c.get("/api/docs").status_code == 404


def test_input_size_limits(client: TestClient, login: Login) -> None:
    r = client.post(
        "/api/runs",
        headers=login("admin"),
        json={"kind": "question", "message": "x" * 4001, "product_code": "ARO"},
    )
    assert r.status_code == 422


def test_rate_limit(settings: Settings) -> None:
    s = Settings(
        run_mode="MOCK",
        env="test",
        data_dir=settings.data_dir,
        evals_dir=settings.evals_dir,
        requests_per_minute=3,
    )
    c = TestClient(create_app(s))
    tok = c.post("/api/auth/dev-login", json={"user_id": "admin"}).json()["access_token"]
    codes = [
        c.get("/api/me", headers={"Authorization": f"Bearer {tok}"}).status_code for _ in range(5)
    ]
    assert codes[:3] == [200, 200, 200] and 429 in codes[3:]


def test_upload_checks_real_file_type(
    client: TestClient, users: list[dict[str, Any]], login: Login
) -> None:
    h = login(pick(users, "claimant")["user_id"])
    fake = client.post(
        "/api/uploads",
        headers=h,
        data={"doc_type": "final_bill"},
        files={"file": ("bill.pdf", b"MZ\x90\x00 not a pdf", "application/pdf")},
    )
    assert fake.status_code == 400
    js = client.post(
        "/api/uploads",
        headers=h,
        data={"doc_type": "final_bill"},
        files={"file": ("x.pdf", b"%PDF-1.4 /JavaScript (app.alert(1))", "application/pdf")},
    )
    assert js.status_code == 400
    store = client.app.state.svc.store  # type: ignore[attr-defined]
    real = next(d for d in store.documents.values() if not d.noisy_scan)
    ok = client.post(
        "/api/uploads",
        headers=h,
        data={"doc_type": real.doc_type.value},
        files={"file": ("doc.pdf", (store.root / real.path).read_bytes(), "application/pdf")},
    )
    assert ok.status_code == 200 and ok.json()["status"] == "released"

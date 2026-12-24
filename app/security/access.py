"""Object-level access control (OWASP API1). Every object read in the API goes through here.

Rules: admin sees everything; an adjuster sees records of their own tenant; a claimant sees only
records of their own customer ID. Unknown and forbidden objects look the same (404), so IDs cannot
be probed.
"""

from __future__ import annotations

from app.datastore import DataStore
from app.security.auth import Principal, Role


class Forbidden(Exception):
    """Mapped to 404 for objects (no existence leak) and 403 for role checks."""


def require_role(p: Principal, *roles: Role) -> None:
    if p.role not in roles:
        raise Forbidden("role")


def _check(p: Principal, tenant_id: str, customer_id: str) -> bool:
    if p.role == "admin":
        return True
    if p.role == "adjuster":
        return p.tenant_id == tenant_id
    return p.tenant_id == tenant_id and p.customer_id == customer_id


def can_view_customer(p: Principal, store: DataStore, customer_id: str) -> bool:
    c = store.customers.get(customer_id)
    return c is not None and _check(p, c.tenant_id, c.customer_id)


def can_view_policy(p: Principal, store: DataStore, policy_id: str) -> bool:
    pol = store.policies.get(policy_id)
    return pol is not None and _check(p, pol.tenant_id, pol.customer_id)


def can_view_claim(p: Principal, store: DataStore, claim_id: str) -> bool:
    c = store.claims.get(claim_id)
    return c is not None and _check(p, c.tenant_id, c.customer_id)


def can_view_document(p: Principal, store: DataStore, document_id: str) -> bool:
    d = store.documents.get(document_id)
    return d is not None and can_view_claim(p, store, d.claim_id)


def can_view_run(p: Principal, owner_sub: str, owner_tenant: str) -> bool:
    if p.role == "admin":
        return True
    if p.role == "adjuster":
        return p.tenant_id == owner_tenant
    return p.sub == owner_sub


def ensure(ok: bool) -> None:
    if not ok:
        raise Forbidden("object")

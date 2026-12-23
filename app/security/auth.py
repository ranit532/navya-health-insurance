"""Stage 0a/0b: verify the token and build the Principal.

Identity never comes from the request body.

MOCK: short-lived HS256 tokens signed with a random per-process key, issued by a dev login that only
exists when RUN_MODE=MOCK and ENV != prod.
AWS: Cognito RS256 tokens verified against the user pool JWKS (issuer, audience/client, expiry).
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import jwt

Role = Literal["claimant", "adjuster", "admin"]
ROLES: tuple[Role, ...] = ("claimant", "adjuster", "admin")
LOCAL_ISSUER = "urn:insurance-genai:mock-login"
LOCAL_AUDIENCE = "insurance-genai-api"
TOKEN_TTL_S = 30 * 60


class AuthError(Exception):
    """Raised for any token problem. The API maps it to a generic 401."""


@dataclass(frozen=True)
class Principal:
    sub: str
    role: Role
    tenant_id: str
    customer_id: str | None
    mfa: bool
    expires_at: int
    display_name: str = ""

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


_LOCAL_KEY = secrets.token_bytes(32)


def issue_local_token(
    sub: str,
    role: Role,
    tenant_id: str,
    customer_id: str | None,
    display_name: str,
    ttl_s: int = TOKEN_TTL_S,
    now: int | None = None,
) -> str:
    now = int(now if now is not None else time.time())
    claims: dict[str, Any] = {
        "iss": LOCAL_ISSUER,
        "aud": LOCAL_AUDIENCE,
        "sub": sub,
        "iat": now,
        "exp": now + ttl_s,
        "custom:role": role,
        "custom:tenant_id": tenant_id,
        "name": display_name,
        # Simulates Cognito MFA for staff roles; real MFA is enforced by the user pool in AWS.
        "amr": ["pwd", "mfa"] if role in ("adjuster", "admin") else ["pwd"],
    }
    if customer_id:
        claims["custom:customer_id"] = customer_id
    return jwt.encode(claims, _LOCAL_KEY, algorithm="HS256")


def _principal_from_claims(claims: dict[str, Any]) -> Principal:
    role = claims.get("custom:role")
    tenant = claims.get("custom:tenant_id")
    if role not in ROLES or not isinstance(tenant, str) or not tenant:
        raise AuthError("token lacks role or tenant")
    customer = claims.get("custom:customer_id")
    if role == "claimant" and not customer:
        raise AuthError("claimant token lacks customer")
    mfa = "mfa" in (claims.get("amr") or [])
    if role in ("adjuster", "admin") and not mfa:
        raise AuthError("staff roles require MFA")
    return Principal(
        sub=str(claims["sub"]),
        role=role,
        tenant_id=tenant,
        customer_id=customer if role == "claimant" else None,
        mfa=mfa,
        expires_at=int(claims["exp"]),
        display_name=str(claims.get("name", "")),
    )


def verify_local_token(token: str) -> Principal:
    try:
        claims = jwt.decode(
            token,
            _LOCAL_KEY,
            algorithms=["HS256"],
            audience=LOCAL_AUDIENCE,
            issuer=LOCAL_ISSUER,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as e:
        raise AuthError("invalid token") from e
    return _principal_from_claims(claims)


def verify_cognito_token(
    token: str,
    issuer: str,
    audience: str,
    key_resolver: Callable[[str], Any] | None = None,
) -> Principal:
    """Verify a Cognito ID token. key_resolver(token) returns the signing key (JWKS in AWS)."""
    if not issuer or not audience:
        raise AuthError("Cognito is not configured")
    try:
        if key_resolver is None:
            jwks = jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=True)
            key = jwks.get_signing_key_from_jwt(token).key
        else:
            key = key_resolver(token)
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as e:
        raise AuthError("invalid token") from e
    if claims.get("token_use") != "id":
        raise AuthError("wrong token type")
    return _principal_from_claims(claims)

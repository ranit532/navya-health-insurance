"""Stage 1 tokeniser: replace Aadhaar, PAN, policy numbers, phones and emails with tokens.

The raw value goes into a vault with a TTL (DynamoDB + KMS + TTL attribute in AWS; memory in MOCK).
Tokens are stable within a vault (HMAC of the value), so the same number gets the same token.
Nothing downstream (cache, prompt, model, logs, traces, UI) ever sees the raw value.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from dataclasses import dataclass, field

from data.generator.identity import verhoeff_valid

AADHAAR_RE = re.compile(r"(?<!\d)([2-9]\d{3})[ -]?(\d{4})[ -]?(\d{4})(?!\d)")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
POLICY_RE = re.compile(r"\bNVH/(?:ARO|FAM|SEN)/\d{4}/\d{7}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
TOKEN_RE = re.compile(r"\[(AADHAAR|PAN|POLICY_NO|PHONE|EMAIL):tk_[0-9a-f]{10}\]")


@dataclass
class TokenizeResult:
    text: str
    found: dict[str, int] = field(default_factory=dict)
    policy_numbers: list[str] = field(default_factory=list)  # raw, for scope checks only

    @property
    def replaced(self) -> int:
        return sum(self.found.values())


class TokenVault:
    def __init__(self, ttl_s: int = 3600) -> None:
        self._key = secrets.token_bytes(32)
        self._ttl = ttl_s
        self._items: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def token_for(self, kind: str, value: str) -> str:
        digest = hmac.new(self._key, f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()[:10]
        token = f"[{kind}:tk_{digest}]"
        with self._lock:
            self._items[token] = (value, time.time() + self._ttl)
        return token

    def resolve(self, token: str) -> str | None:
        """Only for authorised server-side use (never returned to a client or model)."""
        with self._lock:
            item = self._items.get(token)
            if item is None or item[1] < time.time():
                self._items.pop(token, None)
                return None
            return item[0]

    def purge_expired(self) -> int:
        now = time.time()
        with self._lock:
            dead = [k for k, (_, exp) in self._items.items() if exp < now]
            for k in dead:
                del self._items[k]
        return len(dead)

    def __len__(self) -> int:
        return len(self._items)


def _is_aadhaar(m: re.Match[str]) -> bool:
    digits = "".join(m.groups())
    spaced = m.group(0) != digits  # written as 4-4-4 with separators
    return spaced or verhoeff_valid(digits)


def tokenize(text: str, vault: TokenVault) -> TokenizeResult:
    found: dict[str, int] = {}
    policies: list[str] = []

    def sub(kind: str, value: str) -> str:
        found[kind] = found.get(kind, 0) + 1
        return vault.token_for(kind, value)

    def policy_sub(m: re.Match[str]) -> str:
        policies.append(m.group(0))
        return sub("POLICY_NO", m.group(0))

    out = POLICY_RE.sub(policy_sub, text)
    out = EMAIL_RE.sub(lambda m: sub("EMAIL", m.group(0)), out)
    out = PAN_RE.sub(lambda m: sub("PAN", m.group(0)), out)
    out = AADHAAR_RE.sub(
        lambda m: sub("AADHAAR", "".join(m.groups())) if _is_aadhaar(m) else m.group(0), out
    )
    out = PHONE_RE.sub(lambda m: sub("PHONE", m.group(0)), out)
    return TokenizeResult(text=out, found=found, policy_numbers=policies)


def contains_raw_identifier(text: str) -> list[str]:
    """Used by the output guardrail and the leak evaluator."""
    hits: list[str] = []
    if any(_is_aadhaar(m) for m in AADHAAR_RE.finditer(text)):
        hits.append("aadhaar")
    if PAN_RE.search(text):
        hits.append("pan")
    if POLICY_RE.search(text):
        hits.append("policy_no")
    return hits

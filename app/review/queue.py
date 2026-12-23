"""Stage 8b human review: the adjuster queue and an append-only, hash-chained audit log.

The audit log has no update or delete. Each entry stores the hash of the previous entry, so any
change
to history breaks verify(). In AWS this is a DynamoDB table with an IAM policy that denies
UpdateItem/DeleteItem (Phase 3).
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Literal

ReviewStatus = Literal["pending", "accepted", "corrected", "returned"]
Action = Literal["accept", "correct", "return"]


@dataclass
class AuditEntry:
    seq: int
    ts: float
    actor: str
    action: str
    item_id: str
    details: dict[str, Any]
    prev_hash: str
    hash: str

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _digest(
    seq: int, ts: float, actor: str, action: str, item_id: str, details: dict[str, Any], prev: str
) -> str:
    payload = json.dumps([seq, ts, actor, action, item_id, details, prev], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


class AuditLog:
    GENESIS = "0" * 64

    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []
        self._lock = threading.Lock()

    def append(self, actor: str, action: str, item_id: str, details: dict[str, Any]) -> AuditEntry:
        with self._lock:
            seq = len(self._entries) + 1
            prev = self._entries[-1].hash if self._entries else self.GENESIS
            ts = time.time()
            h = _digest(seq, ts, actor, action, item_id, details, prev)
            e = AuditEntry(seq, ts, actor, action, item_id, details, prev, h)
            self._entries.append(e)
            return e

    def entries(self, item_id: str | None = None) -> list[AuditEntry]:
        with self._lock:
            return [e for e in self._entries if item_id is None or e.item_id == item_id]

    def verify(self) -> bool:
        prev = self.GENESIS
        for e in self.entries():
            if e.prev_hash != prev or e.hash != _digest(
                e.seq, e.ts, e.actor, e.action, e.item_id, e.details, e.prev_hash
            ):
                return False
            prev = e.hash
        return True


@dataclass
class ReviewItem:
    item_id: str
    run_id: str
    tenant_id: str
    claim_id: str | None
    customer_ref: str
    created: float
    draft: dict[str, Any]
    mode: str
    status: ReviewStatus = "pending"
    reason: str = "triage draft"
    final_note: str | None = None
    decided_by: str | None = None
    history: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class ReviewQueue:
    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit
        self._items: dict[str, ReviewItem] = {}
        self._lock = threading.Lock()

    def submit(
        self,
        run_id: str,
        tenant_id: str,
        claim_id: str | None,
        customer_ref: str,
        draft: dict[str, Any],
        mode: str,
        reason: str,
    ) -> ReviewItem:
        item = ReviewItem(
            item_id="rv_" + uuid.uuid4().hex[:12],
            run_id=run_id,
            tenant_id=tenant_id,
            claim_id=claim_id,
            customer_ref=customer_ref,
            created=time.time(),
            draft=draft,
            mode=mode,
            reason=reason,
        )
        with self._lock:
            self._items[item.item_id] = item
        self.audit.append(
            "system:pipeline",
            "submitted",
            item.item_id,
            {"run_id": run_id, "reason": reason, "mode": mode},
        )
        return item

    def get(self, item_id: str) -> ReviewItem | None:
        with self._lock:
            return self._items.get(item_id)

    def list(self) -> list[ReviewItem]:
        with self._lock:
            return sorted(self._items.values(), key=lambda i: i.created, reverse=True)

    def decide(
        self, item_id: str, actor: str, action: Action, note: str, corrected: str | None
    ) -> ReviewItem:
        with self._lock:
            item = self._items[item_id]
            if item.status != "pending":
                raise ValueError("item already decided")
            item.status = {"accept": "accepted", "correct": "corrected", "return": "returned"}[
                action
            ]  # type: ignore[assignment]
            item.final_note = corrected if action == "correct" else None
            item.decided_by = actor
            entry = {"ts": time.time(), "actor": actor, "action": action, "note": note[:1000]}
            item.history.append(entry)
        self.audit.append(
            actor, action, item_id, {"note": note[:1000], "corrected": bool(corrected)}
        )
        return item

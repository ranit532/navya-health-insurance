"""Read-only access to the synthetic dataset. In AWS the same data lives in S3/DynamoDB."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from data.generator.models import (
    AdversarialCase,
    Claim,
    ClaimTruth,
    Clause,
    Customer,
    ExtractionCase,
    GeneratedDocument,
    GoldenQuestion,
    Hospital,
    Policy,
    Product,
    Tenant,
)
from data.generator.writer import write_all


def mask_tail(value: str, keep: int = 4) -> str:
    digits = value.replace(" ", "")
    return "X" * max(0, len(digits) - keep) + digits[-keep:]


@dataclass
class DataStore:
    root: Path
    tenants: dict[str, Tenant]
    customers: dict[str, Customer]
    policies: dict[str, Policy]
    hospitals: dict[str, Hospital]
    claims: dict[str, Claim]
    truths: dict[str, ClaimTruth]
    products: dict[str, Product]
    clauses: dict[str, Clause]
    documents: dict[str, GeneratedDocument]
    golden: list[GoldenQuestion]
    extraction: list[ExtractionCase]
    adversarial: list[AdversarialCase]
    as_of: date

    @classmethod
    def load(cls, root: Path) -> DataStore:
        if not (root / "claims.json").exists():
            write_all(root, seed=42)

        def rd(name: str) -> list[dict[str, Any]]:
            data: list[dict[str, Any]] = json.loads((root / name).read_text())
            return data

        products = {p["product_code"]: Product.model_validate(p) for p in rd("products.json")}
        clauses = {c.clause_id: c for p in products.values() for v in p.versions for c in v.clauses}
        meta = json.loads((root / "meta.json").read_text())
        return cls(
            root=root,
            tenants={t["tenant_id"]: Tenant.model_validate(t) for t in rd("tenants.json")},
            customers={c["customer_id"]: Customer.model_validate(c) for c in rd("customers.json")},
            policies={p["policy_id"]: Policy.model_validate(p) for p in rd("policies.json")},
            hospitals={h["hospital_id"]: Hospital.model_validate(h) for h in rd("hospitals.json")},
            claims={c["claim_id"]: Claim.model_validate(c) for c in rd("claims.json")},
            truths={t["claim_id"]: ClaimTruth.model_validate(t) for t in rd("truths.json")},
            products=products,
            clauses=clauses,
            documents={
                d["document_id"]: GeneratedDocument.model_validate(d) for d in rd("documents.json")
            },
            golden=[GoldenQuestion.model_validate(g) for g in rd("evals/golden.json")],
            extraction=[ExtractionCase.model_validate(e) for e in rd("evals/extraction.json")],
            adversarial=[AdversarialCase.model_validate(a) for a in rd("evals/adversarial.json")],
            as_of=date.fromisoformat(meta["as_of"]),
        )

    # ----- lookups used by the pipeline -----
    def documents_for_claim(self, claim_id: str) -> list[GeneratedDocument]:
        return [d for d in self.documents.values() if d.claim_id == claim_id]

    def policies_for_customer(self, customer_id: str) -> list[Policy]:
        return [p for p in self.policies.values() if p.customer_id == customer_id]

    def find_policy_by_no(self, policy_no: str) -> Policy | None:
        return next((p for p in self.policies.values() if p.policy_no == policy_no), None)

    def product_name(self, code: str) -> str:
        return self.products[code].name


_lock = threading.Lock()
_store: DataStore | None = None


def get_store(root: Path) -> DataStore:
    global _store
    with _lock:
        if _store is None or _store.root != root:
            _store = DataStore.load(root)
        return _store

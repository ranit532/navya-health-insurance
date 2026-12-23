"""Stage 3 retrieval with the effective-date filter: effective_from <= date_of_loss < effective_to.

- LocalRetriever (MOCK): hybrid score over clause chunks (hashed vectors + keyword overlap).
- BedrockKbRetriever (AWS): Knowledge Base Retrieve with a metadata filter. Written against the
  documented API; NOT run yet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from app.pipeline.embeddings import cosine, embed, words
from data.generator.models import Clause


@dataclass
class Chunk:
    clause_id: str
    product_code: str
    version: str
    section: str
    title: str
    category: str
    text: str
    effective_from: str
    effective_to: str
    score: float

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class Retriever(Protocol):
    engine: str

    def retrieve(self, query: str, product: str, when: date, k: int = 5) -> list[Chunk]: ...


def date_int(d: date) -> int:
    return int(d.isoformat().replace("-", ""))


def kb_filter(product: str, when: date) -> dict[str, Any]:
    """The Bedrock KB metadata filter. Dates are integers (yyyymmdd) in the sidecar files."""
    d = date_int(when)
    return {
        "andAll": [
            {"equals": {"key": "product_code", "value": product}},
            {"lessThanOrEquals": {"key": "effective_from", "value": d}},
            {"greaterThan": {"key": "effective_to", "value": d}},
        ]
    }


class LocalRetriever:
    engine = "local-hybrid"

    def __init__(self, clauses: list[Clause]) -> None:
        self._clauses = clauses
        self._vecs = {c.clause_id: embed(f"{c.title}. {c.text}") for c in clauses}
        self._words = {c.clause_id: set(words(f"{c.title} {c.title} {c.text}")) for c in clauses}
        n = len(clauses)
        df: dict[str, int] = {}
        for ws in self._words.values():
            for w in ws:
                df[w] = df.get(w, 0) + 1
        self._idf = {w: math.log(1 + n / f) for w, f in df.items()}

    def retrieve(self, query: str, product: str, when: date, k: int = 5) -> list[Chunk]:
        qv = embed(query)
        qw = set(words(query))
        out: list[Chunk] = []
        for c in self._clauses:
            if c.product_code != product or not (c.effective_from <= when < c.effective_to):
                continue
            kw = sum(self._idf.get(w, 0.0) for w in qw & self._words[c.clause_id])
            kw_norm = kw / (sum(self._idf.get(w, 1.0) for w in qw) or 1.0)
            score = 0.45 * max(0.0, cosine(qv, self._vecs[c.clause_id])) + 0.55 * kw_norm
            out.append(
                Chunk(
                    c.clause_id,
                    c.product_code,
                    c.version,
                    c.section,
                    c.title,
                    c.category.value,
                    c.text,
                    c.effective_from.isoformat(),
                    c.effective_to.isoformat(),
                    round(score, 4),
                )
            )
        out.sort(key=lambda ch: (-ch.score, ch.clause_id))
        return out[:k]


class BedrockKbRetriever:  # pragma: no cover - needs AWS; exercised in Phase 3/4
    engine = "bedrock-knowledge-base"

    def __init__(self, kb_id: str, region: str) -> None:
        import boto3
        from botocore.config import Config

        self._kb = kb_id
        self._client = boto3.client(
            "bedrock-agent-runtime",
            region_name=region,
            config=Config(retries={"max_attempts": 1}, read_timeout=10),
        )

    def retrieve(self, query: str, product: str, when: date, k: int = 5) -> list[Chunk]:
        resp = self._client.retrieve(
            knowledgeBaseId=self._kb,
            retrievalQuery={"text": query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {
                    "numberOfResults": k,
                    "filter": kb_filter(product, when),
                }
            },
        )
        out = []
        for r in resp.get("retrievalResults", []):
            m = r.get("metadata", {})
            out.append(
                Chunk(
                    clause_id=str(m.get("clause_id")),
                    product_code=str(m.get("product_code")),
                    version=str(m.get("version")),
                    section=str(m.get("section")),
                    title="",
                    category=str(m.get("category")),
                    text=r["content"]["text"],
                    effective_from=str(m.get("effective_from")),
                    effective_to=str(m.get("effective_to")),
                    score=float(r.get("score", 0.0)),
                )
            )
        return out

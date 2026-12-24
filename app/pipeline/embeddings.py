"""Local stand-in for Titan embeddings: hashed word and bigram vectors, L2-normalised.

Good enough to rank clauses and to match near-identical questions for the cache in MOCK mode.
It is NOT a semantic model: paraphrases score lower than with amazon.titan-embed-text-v2:0.
"""

from __future__ import annotations

import hashlib
import itertools
import math
import re

DIM = 512
STOP = {
    "the",
    "a",
    "an",
    "of",
    "for",
    "to",
    "in",
    "on",
    "is",
    "are",
    "and",
    "or",
    "under",
    "what",
    "how",
    "with",
    "my",
    "i",
    "be",
    "by",
    "at",
    "it",
    "as",
    "does",
    "do",
    "any",
    "this",
    "that",
    "which",
    "long",
    "many",
    "much",
    "after",
    "before",
    "per",
    "if",
    "was",
    "there",
    "claim",
}
SYNONYMS = {
    "eye": "cataract",
    "lens": "cataract",
    "pre-existing": "preexisting",
    "ped": "preexisting",
    "room": "room_rent",
    "rent": "room_rent",
    "icu": "room_rent",
    "copay": "co-payment",
    "co-pay": "co-payment",
    "copayment": "co-payment",
    "deadline": "time_limit",
    "submit": "time_limit",
    "documents": "documents",
    "papers": "documents",
    "pregnancy": "maternity",
    "delivery": "maternity",
    "robotic": "modern",
    "ambulance": "ambulance",
    "grace": "grace",
    "renewal": "grace",
}


def words(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9][a-z0-9\-]*", text.lower())
    return [SYNONYMS.get(t, t) for t in toks if t not in STOP and len(t) > 1]


def _h(token: str) -> tuple[int, float]:
    d = hashlib.blake2b(token.encode(), digest_size=8).digest()
    return int.from_bytes(d[:4], "big") % DIM, 1.0 if d[4] % 2 else -1.0


def embed(text: str) -> list[float]:
    v = [0.0] * DIM
    ws = words(text)
    for t in ws:
        i, s = _h(t)
        v[i] += s
    for a, b in itertools.pairwise(ws):
        i, s = _h(a + "_" + b)
        v[i] += 0.5 * s
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))

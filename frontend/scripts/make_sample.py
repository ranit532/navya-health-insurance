"""Build frontend/public/sample/sample.json: a small masked data sample and one example
MOCK trace, bundled with the site so it still shows something when the system is stopped.

Uses the API's own masked views (as admin) so no raw identifier can leak into the bundle.
Run from the repo root: uv run python frontend/scripts/make_sample.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402

RAW_ID = re.compile(
    r"\b\d{4}\s?\d{4}\s?\d{4}\b|\b[A-Z]{5}\d{4}[A-Z]\b|NVH/(ARO|FAM|SEN)/\d{4}/\d{7}"
)


def main() -> None:
    c = TestClient(create_app())
    tok = c.post("/api/auth/dev-login", json={"user_id": "admin"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    body = {"kind": "question", "message": "What is the room rent limit?", "product_code": "ARO"}
    run_id = c.post("/api/runs", headers=h, json=body).json()["run_id"]
    run = c.get(f"/api/runs/{run_id}", headers=h).json()
    for e in run["events"]:  # span trees are large and add nothing offline
        e["details"].pop("span_tree", None)
    sample = {
        "note": "SYNTHETIC - NOT A REAL POLICY OR PERSON. Masked sample for the stopped state.",
        "customers": c.get("/api/customers?limit=12", headers=h).json()["items"],
        "policies": c.get("/api/policies?limit=12", headers=h).json()["items"],
        "claims": c.get("/api/claims?limit=12", headers=h).json()["items"],
        "products": c.get("/api/products", headers=h).json(),
        "example_run": run,
    }
    text = json.dumps(sample, indent=1, ensure_ascii=False)
    if RAW_ID.search(text):
        raise SystemExit("raw identifier found in sample; refusing to write")
    out = ROOT / "frontend" / "public" / "sample" / "sample.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n")
    print(f"wrote {out.relative_to(ROOT)} ({len(text) // 1024} KiB)")


if __name__ == "__main__":
    main()

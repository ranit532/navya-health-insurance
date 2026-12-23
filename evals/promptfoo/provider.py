"""promptfoo Python provider: runs a question through the in-process MOCK pipeline.

promptfoo calls call_api(prompt, options, context) and checks the returned output with the asserts
in promptfooconfig.yaml. Run:  make promptfoo   (needs Node; uses a pinned promptfoo version).
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

_pipeline: Any = None


def _get() -> Any:
    global _pipeline
    if _pipeline is None:
        from app.config import get_settings
        from app.main import build_services

        svc = build_services(get_settings())
        svc.cache.threshold = 1.01
        _pipeline = svc.pipeline
    return _pipeline


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    from app.pipeline.orchestrator import RunRequest
    from app.security.auth import Principal

    v = context.get("vars", {})
    p = Principal(
        sub="promptfoo",
        role="admin",
        tenant_id="t-retail",
        customer_id=None,
        mfa=True,
        expires_at=2**31 - 1,
    )
    req = RunRequest(
        kind="question",
        message=prompt,
        product_code=v.get("product"),
        date_of_loss=date.fromisoformat(v["date"]) if v.get("date") else None,
    )
    pipe = _get()
    run = pipe.create_run(p, req)
    pipe.execute(run, p, req)
    ans = (run.result or {}).get("answer") or {}
    return {
        "output": json.dumps(
            {
                "status": run.status,
                "mode": run.mode,
                "answer": ans.get("answer", ""),
                "citations": [c["clause_id"] for c in ans.get("citations", [])],
            }
        )
    }

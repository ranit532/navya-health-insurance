"""Ragas faithfulness and context recall, LLM-judged. LIVE only. NOT RUN YET.

Needs: the deployed pipeline (Phase 4), Bedrock access for the judge model
(in.anthropic.claude-sonnet-5-6) and the extra packages, installed only for this run:

  uv run --with ragas --with langchain-aws python -m evals.ragas_live --max-cost-usd 2

Versions of ragas/langchain-aws get pinned with hashes when this first runs (Phase 5). Until then
the MOCK harness reports a deterministic groundedness proxy and says so in every result file.
"""

from __future__ import annotations

import sys


def main() -> int:
    try:
        import ragas  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        print("ragas is not installed; this LIVE-only eval has not been run yet.", file=sys.stderr)
        return 2
    print("Not implemented until Phase 5: needs the LIVE pipeline and a Bedrock judge.")
    return 2


if __name__ == "__main__":
    sys.exit(main())

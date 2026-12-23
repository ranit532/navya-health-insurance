"""CLI: uv run python -m data.generator --seed 42 --out data/output"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .writer import write_all


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the synthetic insurance dataset.")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--scale", type=float, default=1.0, help="1.0 = full size from the spec")
    ap.add_argument("--out", type=Path, default=Path("data/output"))
    ap.add_argument("--no-pdfs", action="store_true", help="skip PDF rendering (faster)")
    args = ap.parse_args(argv)
    counts = write_all(args.out, seed=args.seed, scale=args.scale, pdfs=not args.no_pdfs)
    print(json.dumps({"out": str(args.out), **counts}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

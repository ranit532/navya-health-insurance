"""Load versioned prompts from prompts/<name>/vN.yaml (active versions in prompts/active.yaml)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    task: str
    system: str
    user: str
    output_schema: str

    @property
    def ref(self) -> str:
        return f"{self.name}/{self.version}"

    def render(self, **values: str) -> str:
        # Values are inserted verbatim. Braces inside values are not re-interpreted.
        out = self.user
        for k, v in values.items():
            out = out.replace("{" + k + "}", v)
        return out


def load_prompt(root: Path, name: str, version: str) -> Prompt:
    data = yaml.safe_load((root / name / f"{version}.yaml").read_text())
    if data.get("name") != name or data.get("version") != version:
        raise ValueError(f"prompt file {name}/{version} has mismatched name/version")
    return Prompt(
        name=name,
        version=version,
        task=data["task"],
        system=data["system"].strip(),
        user=data["user"],
        output_schema=data["output_schema"],
    )


@lru_cache(maxsize=8)
def active_prompts(root: Path) -> dict[str, Prompt]:
    active = yaml.safe_load((root / "active.yaml").read_text())
    return {name: load_prompt(root, name, ver) for name, ver in active.items()}

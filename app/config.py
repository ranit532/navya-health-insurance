"""Settings from environment variables. No secrets live here.

RUN_MODE (backend):  MOCK = everything local with a fake model; AWS = real adapters.
A request can additionally ask for DRY_RUN (stop before the LLM) or LIVE (full run).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str, default: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


@dataclass
class Settings:
    run_mode: Literal["MOCK", "AWS"] = "MOCK"
    env: Literal["dev", "prod", "test"] = "dev"
    region: str = "ap-south-1"
    data_dir: Path = ROOT / "data" / "output"
    prompts_dir: Path = ROOT / "prompts"
    evals_dir: Path = ROOT / "evals" / "results"
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])
    # Stage 4 gateway
    model_primary: str = "in.anthropic.claude-sonnet-5"
    model_challenger: str = "in.anthropic.claude-sonnet-5-6"
    model_cheap: str = "in.anthropic.claude-haiku-5-5"
    model_timeout_s: float = 25.0
    tenant_daily_token_budget: int = 400_000
    kill_switch: bool = False
    # Stage 2 cache
    cache_threshold: float = 0.95
    # Stage 1 token vault
    token_ttl_s: int = 3600
    # Limits
    max_text_chars: int = 4000
    max_upload_bytes: int = 5 * 1024 * 1024
    requests_per_minute: int = 120
    runs_per_minute: int = 20
    uploads_per_hour: int = 30
    # Test-only switches (refused when env == prod)
    allow_test_switches: bool = True
    # Observability
    otel_exporter: Literal["none", "console", "otlp"] = "none"
    enable_langfuse: bool = False
    # AWS adapters (Phase 3/4)
    guardrail_id: str = ""
    guardrail_version: str = "DRAFT"
    knowledge_base_id: str = ""
    cognito_issuer: str = ""
    cognito_audience: str = ""

    def __post_init__(self) -> None:
        if self.env == "prod":
            # Test switches and dev login can never be turned on in prod.
            self.allow_test_switches = False
        if "*" in self.cors_origins:
            raise ValueError("CORS wildcard is not allowed; list the app's own origin")

    @property
    def dev_login_enabled(self) -> bool:
        return self.run_mode == "MOCK" and self.env != "prod"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        run_mode="AWS" if os.getenv("RUN_MODE", "MOCK").upper() == "AWS" else "MOCK",
        env=os.getenv("ENV", "dev"),  # type: ignore[arg-type]
        region=os.getenv("AWS_REGION", "ap-south-1"),
        data_dir=Path(os.getenv("DATA_DIR", str(ROOT / "data" / "output"))),
        evals_dir=Path(os.getenv("EVALS_DIR", str(ROOT / "evals" / "results"))),
        cors_origins=_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"),
        tenant_daily_token_budget=int(os.getenv("TENANT_DAILY_TOKEN_BUDGET", "400000")),
        kill_switch=_bool("KILL_SWITCH"),
        cache_threshold=float(os.getenv("CACHE_THRESHOLD", "0.95")),
        otel_exporter=os.getenv("OTEL_EXPORTER", "none"),  # type: ignore[arg-type]
        enable_langfuse=_bool("ENABLE_LANGFUSE"),
        guardrail_id=os.getenv("GUARDRAIL_ID", ""),
        knowledge_base_id=os.getenv("KNOWLEDGE_BASE_ID", ""),
        cognito_issuer=os.getenv("COGNITO_ISSUER", ""),
        cognito_audience=os.getenv("COGNITO_AUDIENCE", ""),
    )

"""Shared fixtures: one MOCK app per test session, plus helpers to log in as demo users."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import ROOT, Settings
from app.main import create_app, demo_users


@pytest.fixture(scope="session")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    return Settings(
        run_mode="MOCK",
        env="test",
        data_dir=ROOT / "data" / "output",
        evals_dir=Path(tmp_path_factory.mktemp("evals")),
        cors_origins=["http://localhost:5173"],
        requests_per_minute=100000,
        runs_per_minute=100000,
    )


@pytest.fixture(scope="session")
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


@pytest.fixture(scope="session")
def users(client: TestClient) -> list[dict[str, Any]]:
    return demo_users(client.app.state.svc.store)  # type: ignore[attr-defined]


@pytest.fixture(scope="session")
def login(client: TestClient) -> Callable[[str], dict[str, str]]:
    cache: dict[str, dict[str, str]] = {}

    def _login(user_id: str) -> dict[str, str]:
        if user_id not in cache:
            r = client.post("/api/auth/dev-login", json={"user_id": user_id})
            assert r.status_code == 200, r.text
            cache[user_id] = {"Authorization": f"Bearer {r.json()['access_token']}"}
        return cache[user_id]

    return _login


def pick(
    users: list[dict[str, Any]], role: str, tenant: str | None = None, index: int = 0
) -> dict[str, Any]:
    found = [u for u in users if u["role"] == role and (tenant is None or u["tenant_id"] == tenant)]
    return found[index]

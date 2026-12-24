"""Stage 4 model gateway (ADR-0004): timeouts, one retry layer with full jitter, a circuit breaker
per model, a fallback chain per task, a per-tenant daily token budget and a global kill switch.
The kill switch and budget are checked BEFORE every model call.
"""

from __future__ import annotations

import concurrent.futures
import random
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from app.pipeline.models import (
    ModelClient,
    ModelError,
    ModelRequest,
    ModelResponse,
    ModelTimeoutError,
    ThrottledError,
    estimate_cost,
    estimate_tokens,
)

Task = Literal["triage_note", "coverage_qa", "extraction", "repair"]


class KillSwitchOn(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class AllModelsFailed(Exception):
    def __init__(self, attempts: list[dict[str, Any]]) -> None:
        super().__init__("all models in the fallback chain failed")
        self.attempts = attempts


@dataclass
class TestSwitches:
    """Per-run, test-only switches. The API refuses them when ENV=prod
    (Settings.allow_test_switches).

    Simulated failures are recorded in the run's attempts but do not trip the shared breakers, so a
    Test lab scenario cannot degrade other users' runs.
    """

    __test__ = False  # not a pytest test class
    fail_models: set[str] = field(default_factory=set)
    invalid_first_output: bool = False
    invalid_done: bool = False


@dataclass
class Breaker:
    threshold: int = 3
    cooldown_s: float = 30.0
    failures: int = 0
    opened_at: float | None = None

    def state(self, now: float) -> str:
        if self.opened_at is None:
            return "closed"
        return "half_open" if now - self.opened_at >= self.cooldown_s else "open"

    def allow(self, now: float) -> bool:
        return self.state(now) != "open"

    def record(self, ok: bool, now: float) -> None:
        if ok:
            self.failures, self.opened_at = 0, None
        else:
            self.failures += 1
            if self.failures >= self.threshold or self.state(now) == "half_open":
                self.opened_at = now


@dataclass
class GatewayResult:
    response: ModelResponse
    model_id: str
    attempts: list[dict[str, Any]]
    fallback_used: bool
    cost_usd: float
    breaker_states: dict[str, str] = field(default_factory=dict)


class ModelGateway:
    def __init__(
        self,
        client: ModelClient,
        chains: dict[str, list[str]],
        tenant_daily_budget: int,
        timeout_s: float = 25.0,
        max_attempts_per_model: int = 2,
        backoff_base_s: float = 0.2,
        backoff_cap_s: float = 2.0,
        kill_switch: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        self.client = client
        self.chains = chains
        self.budget = tenant_daily_budget
        self.timeout_s = timeout_s
        self.max_attempts = max_attempts_per_model
        self.backoff_base, self.backoff_cap = backoff_base_s, backoff_cap_s
        self.kill_switch = kill_switch
        self.breakers: dict[str, Breaker] = {}
        self.usage: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()
        self._rng = rng or random.Random()
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=8)

    # ----- budget -----
    @staticmethod
    def _day() -> str:
        return datetime.now(UTC).date().isoformat()

    def used_today(self, tenant: str) -> int:
        return self.usage.get((tenant, self._day()), 0)

    def preflight(self, tenant: str, estimated_tokens: int) -> dict[str, Any]:
        """Checks done before any model call. Raises if the call must not happen."""
        if self.kill_switch:
            raise KillSwitchOn("kill switch is on")
        used = self.used_today(tenant)
        if used + estimated_tokens > self.budget:
            raise BudgetExceeded(f"tenant budget {self.budget} tokens/day would be exceeded")
        return {
            "kill_switch": False,
            "tenant_tokens_used_today": used,
            "tenant_daily_budget": self.budget,
            "estimated_tokens": estimated_tokens,
        }

    def _charge(self, tenant: str, tokens: int) -> None:
        with self._lock:
            k = (tenant, self._day())
            self.usage[k] = self.usage.get(k, 0) + tokens

    def breaker(self, model_id: str) -> Breaker:
        return self.breakers.setdefault(model_id, Breaker())

    def _backoff(self, attempt: int) -> float:
        # full jitter: sleep a random time in [0, min(cap, base * 2^attempt)]
        return self._rng.uniform(0, min(self.backoff_cap, self.backoff_base * (2**attempt)))

    def _invoke_with_timeout(self, req: ModelRequest) -> ModelResponse:
        fut = self._pool.submit(self.client.invoke, req)
        try:
            return fut.result(timeout=self.timeout_s)
        except concurrent.futures.TimeoutError as e:
            fut.cancel()
            raise ModelTimeoutError(f"no answer within {self.timeout_s}s") from e

    # ----- call -----
    def call(
        self,
        task: Task,
        tenant: str,
        system: str,
        user: str,
        schema: dict[str, Any],
        max_tokens: int = 1500,
        switches: TestSwitches | None = None,
    ) -> GatewayResult:
        self.preflight(tenant, estimate_tokens(system + user) + max_tokens)
        attempts: list[dict[str, Any]] = []
        chain = self.chains[task]
        for idx, model_id in enumerate(chain):
            br = self.breaker(model_id)
            now = time.monotonic()
            if not br.allow(now):
                attempts.append(
                    {
                        "model": model_id,
                        "attempt": 0,
                        "outcome": "breaker_open",
                        "latency_ms": 0,
                        "backoff_s": 0,
                    }
                )
                continue
            for attempt in range(1, self.max_attempts + 1):
                if self.kill_switch:
                    raise KillSwitchOn("kill switch turned on during the run")
                t0 = time.perf_counter()
                simulated = bool(switches and model_id in switches.fail_models)
                try:
                    if simulated:
                        raise ThrottledError(f"simulated throttling of {model_id} (test switch)")
                    resp = self._invoke_with_timeout(
                        ModelRequest(model_id, task, system, user, schema, max_tokens)
                    )
                except ModelError as e:
                    if not simulated:
                        br.record(False, time.monotonic())
                    backoff = self._backoff(attempt) if e.retryable else 0.0
                    attempts.append(
                        {
                            "model": model_id,
                            "attempt": attempt,
                            "outcome": type(e).__name__,
                            "simulated": simulated,
                            "error": str(e)[:160],
                            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                            "backoff_s": round(backoff, 3),
                        }
                    )
                    if (
                        not e.retryable
                        or attempt == self.max_attempts
                        or not br.allow(time.monotonic())
                    ):
                        break
                    time.sleep(backoff)
                    continue
                br.record(True, time.monotonic())
                self._charge(tenant, resp.tokens_in + resp.tokens_out)
                if (
                    switches
                    and switches.invalid_first_output
                    and not switches.invalid_done
                    and task in ("triage_note", "coverage_qa")
                ):
                    switches.invalid_done = True
                    resp.text = resp.text[: max(10, len(resp.text) // 3)]  # truncated JSON
                    attempts.append(
                        {
                            "model": model_id,
                            "attempt": attempt,
                            "outcome": "output_truncated_by_test_switch",
                            "simulated": True,
                            "latency_ms": 0,
                            "backoff_s": 0,
                        }
                    )
                attempts.append(
                    {
                        "model": model_id,
                        "attempt": attempt,
                        "outcome": "ok",
                        "latency_ms": round(resp.latency_ms, 2),
                        "backoff_s": 0,
                    }
                )
                now = time.monotonic()
                return GatewayResult(
                    response=resp,
                    model_id=model_id,
                    attempts=attempts,
                    fallback_used=idx > 0,
                    cost_usd=estimate_cost(model_id, resp.tokens_in, resp.tokens_out),
                    breaker_states={m: b.state(now) for m, b in self.breakers.items()},
                )
        raise AllModelsFailed(attempts)

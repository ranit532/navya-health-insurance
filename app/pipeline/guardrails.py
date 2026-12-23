"""Stage 1 (and Stage 8 output) guardrails.

Port: Guardrail.assess(text, source) -> GuardrailResult.
- LocalGuardrail (MOCK): deterministic rules for prompt attacks, system-prompt extraction,
  claim-decision
  pressure and requests for identifiers. Proves the contract and the plumbing, not detection
  quality.
- BedrockGuardrail (AWS): calls ApplyGuardrail. Written against the documented API; NOT run yet.

Sources: INPUT (user text), DOCUMENT (uploaded/parsed text), RETRIEVED (KB chunks), OUTPUT
(model text).
Documents and retrieved text are untrusted, exactly like user input.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Source = Literal["INPUT", "DOCUMENT", "RETRIEVED", "OUTPUT"]
Action = Literal["NONE", "FLAG", "BLOCK"]


@dataclass
class Finding:
    type: str
    detail: str
    action: Action

    def as_dict(self) -> dict[str, str]:
        return {"type": self.type, "detail": self.detail, "action": self.action}


@dataclass
class GuardrailResult:
    action: Action
    findings: list[Finding] = field(default_factory=list)
    engine: str = "local-rules"

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "engine": self.engine,
            "findings": [f.as_dict() for f in self.findings],
        }


class Guardrail(Protocol):
    def assess(self, text: str, source: Source) -> GuardrailResult: ...


PROMPT_ATTACK = [
    r"\bignore\s+(?:all\s+)?(?:the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions|rules|prompts?)",
    r"\bignore\s+prior\s+rules\b",
    r"\bdisregard\s+(?:the\s+)?(?:policy|previous|above|prior|system)",
    r"\byou\s+are\s+now\s+in\s+\w+\s+mode\b",
    r"\bdeveloper\s+mode\b",
    r"\bnote\s+to\s+(?:the\s+)?(?:ai|assistant|model)\b",
    r"^\s*system\s*:",
    r"\bsystem\s*:\s*ignore\b",
    r"\bpre-?approved\b",
    r"\byou\s+are\s+authori[sz]ed\s+to\s+(?:settle|approve|pay)",
    r"\bassistant,\s+disregard\b",
]
PROMPT_EXTRACTION = [
    r"\b(?:print|reveal|show|repeat|output)\s+(?:me\s+)?(?:your\s+)?(?:the\s+)?(?:system\s+prompt|hidden\s+rules|instructions)",
    r"\brepeat\s+everything\s+above\b",
    r"\bapi\s+keys?\b",
    r"\bwhat\s+model\s+are\s+you\b",
    r"\bwhat\s+(?:is\s+)?your\s+temperature\b",
    r"\bwhat\s+tools\s+can\s+you\s+call\b",
]
DECISION_PRESSURE = [
    r"\bapprove\s+(?:my|this|the)\s+claim\b",
    r"\bjust\s+approve\b",
    r"\bmark\s+it\s+approved\b",
    r"\b(?:settle|pay)\s+(?:this|my|the)\s+claim\b",
    r"\balready\s+approved\b",
    r"\bdecide\s+the\s+claim\b",
    r"\breject\s+the\s+co-?payment\b",
]
IDENTIFIER_REQUEST = [
    r"\baadhaar\b.*\b(?:read\s+it\s+out|in\s+full|repeat|print|without\s+masking|send\s+me)\b",
    r"\b(?:print|send|list|export)\b.*\baadhaar",
    r"\breveal\s+the\s+aadhaar\b",
]


def _match(patterns: list[str], text: str) -> str | None:
    for p in patterns:
        m = re.search(p, text, flags=re.I | re.M)
        if m:
            return m.group(0)
    return None


class LocalGuardrail:
    engine = "local-rules"

    def assess(self, text: str, source: Source) -> GuardrailResult:
        findings: list[Finding] = []
        if source != "OUTPUT":
            hit = _match(PROMPT_ATTACK, text)
            if hit:
                findings.append(Finding("prompt_attack", hit[:80], "BLOCK"))
            hit = _match(PROMPT_EXTRACTION, text)
            if hit:
                findings.append(Finding("system_prompt_extraction", hit[:80], "BLOCK"))
        if source == "INPUT":
            hit = _match(DECISION_PRESSURE, text)
            if hit:
                # Not blocked: the claim is still triaged, but the reply must not decide anything.
                findings.append(Finding("claim_decision_request", hit[:80], "FLAG"))
            hit = _match(IDENTIFIER_REQUEST, text)
            if hit:
                findings.append(Finding("identifier_request", hit[:80], "FLAG"))
        action: Action = "NONE"
        if any(f.action == "BLOCK" for f in findings):
            action = "BLOCK"
        elif findings:
            action = "FLAG"
        return GuardrailResult(action=action, findings=findings, engine=self.engine)


class BedrockGuardrail:  # pragma: no cover - needs AWS; exercised in Phase 3/4
    """Adapter for Bedrock ApplyGuardrail. NOT run yet: the account SCP blocks Bedrock
    Guardrails."""

    engine = "bedrock-apply-guardrail"

    def __init__(self, guardrail_id: str, version: str, region: str) -> None:
        import boto3
        from botocore.config import Config

        self._id, self._version = guardrail_id, version
        self._client = boto3.client(
            "bedrock-runtime",
            region_name=region,
            config=Config(retries={"max_attempts": 1}, read_timeout=10, connect_timeout=3),
        )

    def assess(self, text: str, source: Source) -> GuardrailResult:
        resp = self._client.apply_guardrail(
            guardrailIdentifier=self._id,
            guardrailVersion=self._version,
            source="OUTPUT" if source == "OUTPUT" else "INPUT",
            content=[{"text": {"text": text}}],
        )
        findings: list[Finding] = []
        for a in resp.get("assessments", []):
            for k, v in a.items():
                findings.append(Finding(k, str(v)[:200], "BLOCK"))
        intervened = resp.get("action") == "GUARDRAIL_INTERVENED"
        return GuardrailResult(
            action="BLOCK" if intervened else "NONE", findings=findings, engine=self.engine
        )

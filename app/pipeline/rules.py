"""Deterministic rule engine: facts the model should not compute (dates, months served, sums).

For a claim on record it reuses the same rules that produced the dataset ground truth
(data.generator.core.truth_for). For a new claim typed in chat it computes what it can from the
policy, the date of loss and the documents supplied.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from data.generator.core import months_between, truth_for
from data.generator.models import Claim, DocumentType, Member, Policy
from data.generator.wordings import version_in_force

REQUIRED = [d.value for d in DocumentType]


def facts_for_claim(claim: Claim, policy: Policy, member: Member, as_of: date) -> dict[str, Any]:
    t = truth_for(claim, policy, member, as_of)
    p = version_in_force(policy.product_code, claim.date_of_loss)
    sections = sorted({cid.rsplit("-", 1)[-1] for cid in t.applicable_clause_ids})
    return {
        "source": "claim record",
        "wording_version": t.wording_version,
        "flags": [f.value for f in t.flags],
        "missing_documents": [d.value for d in t.missing_documents],
        "relevant_sections": sections,
        "months_of_continuous_cover": months_between(policy.first_inception, claim.date_of_loss),
        "specified_disease_wait_months": p.specified_wait_months,
        "ped_wait_months": p.ped_wait_months,
        "policy_period": [policy.start_date.isoformat(), policy.end_date.isoformat()],
        "policy_status": policy.status,
        "bill_lines_sum": sum(line.amount for line in claim.bill_lines),
        "bill_total_printed": claim.bill_total,
        "room_rent_limit_per_day": int(policy.sum_insured * p.room_rent_pct / 100),
        "room_rent_charged_per_day": claim.room_rent_per_day,
        "duplicate_of_existing_claim": bool(claim.duplicate_of),
    }


def facts_for_new_claim(
    policy: Policy, date_of_loss: date, doc_types: list[str], is_accident: bool = False
) -> dict[str, Any]:
    p = version_in_force(policy.product_code, date_of_loss)
    flags: list[str] = []
    sections = {"2.1", "6.2"}
    if not (policy.start_date <= date_of_loss < policy.end_date):
        flags.append("outside_policy_period")
        sections.add("7.1")
        if policy.status == "lapsed":
            flags.append("lapsed_policy")
    if not is_accident and date_of_loss < policy.first_inception + timedelta(
        days=p.initial_wait_days
    ):
        flags.append("initial_waiting_period")
        sections.add("3.1")
    missing = [d for d in REQUIRED if d not in doc_types]
    if "discharge_summary" in missing:
        flags.append("missing_discharge_summary")
    if missing:
        flags.append("missing_documents")
    return {
        "source": "chat intake",
        "wording_version": f"{policy.product_code}-{p.version}",
        "flags": flags,
        "missing_documents": missing,
        "relevant_sections": sorted(sections),
        "months_of_continuous_cover": months_between(policy.first_inception, date_of_loss),
        "specified_disease_wait_months": p.specified_wait_months,
        "ped_wait_months": p.ped_wait_months,
        "policy_period": [policy.start_date.isoformat(), policy.end_date.isoformat()],
        "policy_status": policy.status,
    }

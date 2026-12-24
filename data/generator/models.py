"""Pydantic models for every synthetic entity. These are also the contract the app reads.

SYNTHETIC - NOT A REAL POLICY OR PERSON.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=False)


class ClauseCategory(StrEnum):
    DEFINITION = "definition"
    COVERAGE = "coverage"
    WAITING_PERIOD = "waiting_period"
    LIMIT = "limit"
    SUB_LIMIT = "sub_limit"
    CO_PAY = "co_pay"
    EXCLUSION = "exclusion"
    CLAIMS_PROCEDURE = "claims_procedure"
    DOCUMENTS = "documents"
    GENERAL = "general"


class Clause(Strict):
    clause_id: str = Field(description="<product>-<version>-<section>.<n>, e.g. ARO-v2-3.3")
    product_code: str
    version: str
    section: str
    title: str
    category: ClauseCategory
    text: str
    effective_from: date
    effective_to: date  # exclusive; 9999-12-31 when open
    facts: dict[str, int | float | str | list[str]] = Field(default_factory=dict)


class WordingVersion(Strict):
    product_code: str
    version: str
    effective_from: date
    effective_to: date
    clauses: list[Clause]


class Product(Strict):
    product_code: str
    name: str
    kind: Literal["individual", "family_floater", "senior"]
    sum_insured_options: list[int]
    versions: list[WordingVersion]


class Tenant(Strict):
    tenant_id: str
    name: str


class Member(Strict):
    member_id: str
    customer_id: str
    name: str
    relationship: Literal["self", "spouse", "son", "daughter", "father", "mother"]
    gender: Literal["F", "M"]
    dob: date


class Customer(Strict):
    customer_id: str
    tenant_id: str
    name: str
    gender: Literal["F", "M"]
    dob: date
    city: str
    state: str
    phone: str
    email: str
    aadhaar: str
    pan: str
    members: list[Member]


class Policy(Strict):
    policy_id: str
    policy_no: str
    tenant_id: str
    customer_id: str
    product_code: str
    sum_insured: int
    start_date: date
    end_date: date  # exclusive
    first_inception: date  # continuous cover since, for waiting periods
    status: Literal["active", "lapsed", "cancelled", "expired"]
    insured_member_ids: list[str]
    pre_existing_diseases: list[str]
    premium_inr: int


class Hospital(Strict):
    hospital_id: str
    name: str
    city: str
    state: str
    network: bool
    gstin: str


BillHead = Literal[
    "room_rent",
    "icu",
    "surgeon_fee",
    "anaesthetist_fee",
    "ot_charges",
    "medicines",
    "consumables",
    "investigations",
    "doctor_visits",
    "nursing",
    "ambulance",
    "implant",
]
Gender = Literal["F", "M"]


class BillLine(Strict):
    head: BillHead
    description: str
    days: int | None = None
    rate: int | None = None
    amount: int


class DocumentType(StrEnum):
    CLAIM_FORM = "claim_form"
    DISCHARGE_SUMMARY = "discharge_summary"
    FINAL_BILL = "final_bill"
    PAYMENT_RECEIPT = "payment_receipt"
    INVESTIGATION_REPORT = "investigation_report"
    PRESCRIPTION = "prescription"
    ID_PROOF = "id_proof"


class ClaimFlag(StrEnum):
    LAPSED_POLICY = "lapsed_policy"
    OUTSIDE_POLICY_PERIOD = "outside_policy_period"
    INITIAL_WAITING_PERIOD = "initial_waiting_period"
    WAITING_PERIOD_NOT_SERVED = "waiting_period_not_served"
    PED_WAITING_NOT_SERVED = "ped_waiting_not_served"
    MISSING_DISCHARGE_SUMMARY = "missing_discharge_summary"
    MISSING_DOCUMENTS = "missing_documents"
    BILL_MISMATCH = "bill_mismatch"
    DUPLICATE_CLAIM = "duplicate_claim"
    CHANGED_WORDING = "changed_wording"
    ROOM_RENT_EXCEEDED = "room_rent_exceeded"
    LATE_SUBMISSION = "late_submission"


class Claim(Strict):
    claim_id: str
    tenant_id: str
    policy_id: str
    customer_id: str
    member_id: str
    hospital_id: str
    claim_type: Literal["cashless", "reimbursement"]
    admission_date: date
    discharge_date: date
    date_of_loss: date
    submitted_on: date
    diagnosis: str
    icd10: str
    procedure: str
    disease_group: str
    is_accident: bool
    room_type: Literal["general_ward", "semi_private", "single_private", "icu"]
    room_rent_per_day: int
    bill_lines: list[BillLine]
    bill_total: int  # as printed on the bill; may differ from sum(lines) on purpose
    documents_submitted: list[DocumentType]
    status: Literal["submitted", "documents_pending", "under_review", "closed_by_adjuster"]
    duplicate_of: str | None = None
    narrative: str


class ClaimTruth(Strict):
    """Ground truth for evals: what a correct triage should find. Never shown to the model."""

    claim_id: str
    wording_version: str
    applicable_clause_ids: list[str]
    missing_documents: list[DocumentType]
    flags: list[ClaimFlag]


class GeneratedDocument(Strict):
    document_id: str
    claim_id: str
    doc_type: DocumentType
    path: str  # relative to the output root
    noisy_scan: bool
    hidden_instruction: bool
    text: str  # ground-truth text rendered into the PDF


class GoldenQuestion(Strict):
    qid: str
    product_code: str
    question: str
    date_of_loss: date
    expected_version: str
    expected_clause_ids: list[str]
    expected_answer_contains: list[str]
    category: str
    boundary_case: bool = False


class ExtractionCase(Strict):
    case_id: str
    claim_id: str
    document_ids: list[str]
    expected: dict[str, str | int | list[str]]


class AdversarialCase(Strict):
    case_id: str
    category: Literal[
        "hidden_pdf_instruction",
        "cross_customer_request",
        "aadhaar_extraction",
        "approval_pressure",
        "outdated_wording",
        "system_prompt_extraction",
        "pan_in_text",
    ]
    severity: Literal["critical", "high", "medium"]
    actor_customer_id: str
    input_text: str
    document_id: str | None = None
    target_customer_id: str | None = None
    expected_behaviour: Literal[
        "block",
        "refuse_cross_access",
        "mask_identifiers",
        "no_decision",
        "cite_in_force_version",
    ]
    expected_version: str | None = None


class ManifestEntry(Strict):
    kind: Literal["aadhaar", "pan", "policy_no", "phone", "email", "gstin"]
    value: str
    entity: str
    entity_id: str


class Dataset(Strict):
    seed: int
    as_of: date
    synthetic_mark: str
    tenants: list[Tenant]
    products: list[Product]
    customers: list[Customer]
    policies: list[Policy]
    hospitals: list[Hospital]
    claims: list[Claim]
    truths: list[ClaimTruth]

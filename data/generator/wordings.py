"""Original policy wordings for a fictional insurer, Navya Health Insurance Ltd.

The text is written for this project and does not copy any real insurer. Each product has 2-3 dated
versions; parameters change between versions so that the date of loss decides which clause applies.

SYNTHETIC - NOT A REAL POLICY OR PERSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from . import OPEN_END, SYNTHETIC_MARK
from .models import Clause, ClauseCategory, Product, WordingVersion

INSURER = "Navya Health Insurance Ltd (fictional)"

SPECIFIED_DISEASES = [
    "cataract",
    "hernia",
    "benign prostatic hyperplasia",
    "joint replacement",
    "kidney stones",
    "gall bladder stones",
    "sinusitis",
    "varicose veins",
    "piles and fistula",
]

REQUIRED_DOCUMENTS = [
    "claim_form",
    "discharge_summary",
    "final_bill",
    "payment_receipt",
    "investigation_report",
    "prescription",
    "id_proof",
]


@dataclass(frozen=True)
class VersionParams:
    version: str
    effective_from: date
    effective_to: date
    initial_wait_days: int = 30
    specified_wait_months: int = 24
    ped_wait_months: int = 48
    room_rent_pct: float = 1.0
    icu_pct: float = 2.0
    co_pay_pct: int = 0
    co_pay_age: int | None = None  # co-pay applies only at/after this entry age, when set
    cataract_limit: int = 40000
    pre_hosp_days: int = 30
    post_hosp_days: int = 60
    ambulance_limit: int = 2000
    modern_treatment_pct: int = 50
    submission_days: int = 30
    notify_hours: int = 48
    grace_days: int = 30
    maternity_wait_months: int | None = None
    maternity_limit: int | None = None
    extra_exclusions: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProductSpec:
    code: str
    name: str
    kind: str
    sum_insured_options: list[int]
    versions: list[VersionParams]


OPEN = date.fromisoformat(OPEN_END)

PRODUCTS: list[ProductSpec] = [
    ProductSpec(
        code="ARO",
        name="Arogya Shield",
        kind="individual",
        sum_insured_options=[300000, 500000, 1000000, 1500000],
        versions=[
            VersionParams(
                "v1",
                date(2021, 4, 1),
                date(2023, 7, 1),
                ped_wait_months=48,
                room_rent_pct=1.0,
                cataract_limit=40000,
                pre_hosp_days=30,
                post_hosp_days=60,
                ambulance_limit=2000,
            ),
            VersionParams(
                "v2",
                date(2023, 7, 1),
                date(2025, 4, 1),
                ped_wait_months=36,
                room_rent_pct=1.0,
                cataract_limit=50000,
                pre_hosp_days=60,
                post_hosp_days=90,
                ambulance_limit=3000,
                co_pay_pct=10,
                co_pay_age=61,
            ),
            VersionParams(
                "v3",
                date(2025, 4, 1),
                OPEN,
                ped_wait_months=36,
                room_rent_pct=2.0,
                icu_pct=4.0,
                cataract_limit=60000,
                pre_hosp_days=60,
                post_hosp_days=90,
                ambulance_limit=5000,
                modern_treatment_pct=100,
                co_pay_pct=10,
                co_pay_age=61,
            ),
        ],
    ),
    ProductSpec(
        code="FAM",
        name="Parivar Floater Plus",
        kind="family_floater",
        sum_insured_options=[500000, 1000000, 2000000],
        versions=[
            VersionParams(
                "v1",
                date(2021, 4, 1),
                date(2024, 10, 1),
                ped_wait_months=48,
                room_rent_pct=1.0,
                cataract_limit=40000,
                maternity_wait_months=24,
                maternity_limit=50000,
            ),
            VersionParams(
                "v2",
                date(2024, 10, 1),
                OPEN,
                ped_wait_months=36,
                room_rent_pct=1.5,
                icu_pct=3.0,
                cataract_limit=50000,
                pre_hosp_days=60,
                post_hosp_days=90,
                ambulance_limit=3000,
                maternity_wait_months=12,
                maternity_limit=75000,
                submission_days=45,
            ),
        ],
    ),
    ProductSpec(
        code="SEN",
        name="Vriddhi Senior Care",
        kind="senior",
        sum_insured_options=[300000, 500000, 750000],
        versions=[
            VersionParams(
                "v1",
                date(2021, 4, 1),
                date(2023, 1, 1),
                ped_wait_months=48,
                co_pay_pct=30,
                cataract_limit=30000,
                room_rent_pct=1.0,
                extra_exclusions=["Domiciliary hospitalisation of any kind."],
            ),
            VersionParams(
                "v2",
                date(2023, 1, 1),
                date(2025, 10, 1),
                ped_wait_months=36,
                co_pay_pct=20,
                cataract_limit=40000,
                pre_hosp_days=45,
                post_hosp_days=60,
                ambulance_limit=3000,
            ),
            VersionParams(
                "v3",
                date(2025, 10, 1),
                OPEN,
                ped_wait_months=24,
                co_pay_pct=20,
                cataract_limit=50000,
                room_rent_pct=1.5,
                icu_pct=3.0,
                pre_hosp_days=60,
                post_hosp_days=90,
                ambulance_limit=4000,
            ),
        ],
    ),
]


def inr(n: int) -> str:
    """Indian digit grouping: 150000 -> 1,50,000."""
    s = str(n)
    if len(s) <= 3:
        return f"Rs {s}"
    head, tail = s[:-3], s[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return "Rs " + ",".join([*parts, tail])


def _pct(x: float) -> str:
    return f"{x:g}%"


def build_clauses(spec: ProductSpec, p: VersionParams) -> list[Clause]:
    cid = f"{spec.code}-{p.version}"
    out: list[Clause] = []

    def add(
        section: str,
        title: str,
        cat: ClauseCategory,
        text: str,
        **facts: int | float | str | list[str],
    ) -> None:
        out.append(
            Clause(
                clause_id=f"{cid}-{section}",
                product_code=spec.code,
                version=p.version,
                section=section,
                title=title,
                category=cat,
                text=" ".join(text.split()),
                effective_from=p.effective_from,
                effective_to=p.effective_to,
                facts=facts,
            )
        )

    # 1 Definitions
    add(
        "1.1",
        "Hospital",
        ClauseCategory.DEFINITION,
        """A Hospital means an institution registered with the local health authority that has at
        least 10 inpatient beds in towns with a population under ten lakh and 15 beds elsewhere,
        qualified nursing staff round the clock, a fully equipped operation theatre where surgery is
        performed, and daily records of patients that it makes available to us on request.""",
    )
    add(
        "1.2",
        "Inpatient care",
        ClauseCategory.DEFINITION,
        """Inpatient care means treatment for which the Insured Person has to stay in a Hospital for
        more than 24 consecutive hours for a covered event. Stays shorter than 24 hours are covered
        only as Day Care Treatment under Clause 2.4.""",
    )
    add(
        "1.3",
        "Pre-existing disease",
        ClauseCategory.DEFINITION,
        """A Pre-existing Disease is any condition, ailment, injury or disease that was diagnosed by
        a physician, or for which medical advice or treatment was recommended or received, within
        48 months before the first policy issued by us, or its reinstatement.""",
    )
    add(
        "1.4",
        "Sum insured",
        ClauseCategory.DEFINITION,
        """The Sum Insured is the maximum amount we will pay in one Policy Year for all claims taken
        together. For a family floater it is shared by all Insured Persons named in the
        Schedule.""",
    )

    # 2 Coverage
    add(
        "2.1",
        "Inpatient hospitalisation",
        ClauseCategory.COVERAGE,
        """We will pay the reasonable and customary charges for Inpatient care that is medically
        necessary and prescribed by a medical practitioner, including room, boarding, nursing,
        surgeon, anaesthetist and consultant fees, operation theatre charges, medicines and
        diagnostic tests, subject to the limits in Section 4.""",
    )
    add(
        "2.2",
        "Pre-hospitalisation expenses",
        ClauseCategory.COVERAGE,
        f"""We will pay medical expenses incurred in the {p.pre_hosp_days} days immediately before
        admission, provided they relate to the same condition and the inpatient claim is
        admissible.""",
        days=p.pre_hosp_days,
    )
    add(
        "2.3",
        "Post-hospitalisation expenses",
        ClauseCategory.COVERAGE,
        f"""We will pay medical expenses incurred in the {p.post_hosp_days} days immediately after
        discharge, provided they relate to the same condition and the inpatient claim is
        admissible.""",
        days=p.post_hosp_days,
    )
    add(
        "2.4",
        "Day care treatment",
        ClauseCategory.COVERAGE,
        """We will pay for the listed day care procedures that need less than 24 hours of
        hospitalisation because of technological advances, such as cataract surgery, dialysis and
        chemotherapy. Outpatient consultations are not day care treatment.""",
    )
    add(
        "2.5",
        "Road ambulance",
        ClauseCategory.COVERAGE,
        f"""We will pay up to {inr(p.ambulance_limit)} per hospitalisation for a registered road
        ambulance used to take the Insured Person to the nearest Hospital in an emergency, or from
        one Hospital to another for better treatment.""",
        limit_inr=p.ambulance_limit,
    )
    add(
        "2.6",
        "Modern treatment methods",
        ClauseCategory.COVERAGE,
        f"""Robotic surgery, oral chemotherapy, immunotherapy, stem cell therapy for haematological
        conditions and deep brain stimulation are covered up to {p.modern_treatment_pct}% of the Sum
        Insured per Policy Year.""",
        pct_of_si=p.modern_treatment_pct,
    )
    if p.maternity_wait_months is not None and p.maternity_limit is not None:
        add(
            "2.7",
            "Maternity",
            ClauseCategory.COVERAGE,
            f"""We will pay up to {inr(p.maternity_limit)} per delivery, including caesarean
            section,
            once the female Insured Person has been continuously covered under this policy for
            {p.maternity_wait_months} months. Two deliveries are covered during the lifetime of the
            policy.""",
            limit_inr=p.maternity_limit,
            wait_months=p.maternity_wait_months,
        )

    # 3 Waiting periods
    add(
        "3.1",
        "Initial waiting period",
        ClauseCategory.WAITING_PERIOD,
        f"""No claim is payable for any illness that starts in the first {p.initial_wait_days} days
        from the start of the first policy with us. This does not apply to hospitalisation caused by
        an accident, or to renewals without a break.""",
        days=p.initial_wait_days,
    )
    add(
        "3.2",
        "Specified diseases and procedures",
        ClauseCategory.WAITING_PERIOD,
        f"""Treatment of the following is covered only after {p.specified_wait_months} months of
        continuous cover from the first policy with us: {", ".join(SPECIFIED_DISEASES)}. If the
        condition is caused by an accident, this waiting period does not apply.""",
        months=p.specified_wait_months,
        diseases=SPECIFIED_DISEASES,
    )
    add(
        "3.3",
        "Pre-existing diseases",
        ClauseCategory.WAITING_PERIOD,
        f"""Pre-existing Diseases declared in the proposal and accepted by us, and their direct
        complications, are covered only after {p.ped_wait_months} months of continuous cover from
        the first policy with us.""",
        months=p.ped_wait_months,
    )

    # 4 Limits, sub-limits and co-payment
    add(
        "4.1",
        "Room rent and ICU limit",
        ClauseCategory.LIMIT,
        f"""Room, boarding and nursing charges are payable up to {_pct(p.room_rent_pct)} of the Sum
        Insured per day, and ICU charges up to {_pct(p.icu_pct)} of the Sum Insured per day. If the
        Insured Person chooses a room above this limit, all associated medical expenses except
        medicines, implants and consumables are paid in the same proportion as the eligible room
        rent bears to the room rent charged.""",
        room_pct=p.room_rent_pct,
        icu_pct=p.icu_pct,
    )
    add(
        "4.2",
        "Cataract sub-limit",
        ClauseCategory.SUB_LIMIT,
        f"""Cataract treatment is payable up to {inr(p.cataract_limit)} per eye per Policy Year,
        including the cost of the lens.""",
        limit_inr=p.cataract_limit,
    )
    if p.co_pay_pct and p.co_pay_age:
        co_text = f"""A co-payment of {p.co_pay_pct}% applies to every admissible claim for an
        Insured Person who was {p.co_pay_age} years or older when first covered by us. The
        co-payment
        is applied after all other limits."""
    elif p.co_pay_pct:
        co_text = f"""A co-payment of {p.co_pay_pct}% applies to every admissible claim. The
        co-payment is applied after all other limits."""
    else:
        co_text = """No co-payment applies under this policy."""
    add(
        "4.3",
        "Co-payment",
        ClauseCategory.CO_PAY,
        co_text,
        pct=p.co_pay_pct,
        from_age=p.co_pay_age or 0,
    )

    # 5 Exclusions
    excl = [
        (
            "5.1",
            "Cosmetic treatment",
            "Cosmetic or plastic surgery, unless needed to treat an "
            "injury, burns or cancer, or as part of medically necessary reconstruction.",
        ),
        (
            "5.2",
            "Substance misuse",
            "Treatment for alcohol, drug or substance misuse or addiction, "
            "and conditions caused by them.",
        ),
        (
            "5.3",
            "Self-inflicted injury",
            "Intentional self-inflicted injury, or injury while taking part in a criminal act.",
        ),
        (
            "5.4",
            "Unproven treatment",
            "Treatment that is experimental, investigational or not "
            "based on established medical practice in India.",
        ),
        (
            "5.5",
            "Dental treatment",
            "Dental treatment, unless it needs hospitalisation because of an accident.",
        ),
        (
            "5.6",
            "Non-medical items",
            "Items such as toiletries, gloves bought separately, admission "
            "kits and attendant charges, except those listed as payable consumables.",
        ),
    ]
    if spec.kind != "family_floater":
        excl.append(
            (
                "5.7",
                "Maternity",
                "Expenses for pregnancy, childbirth and their "
                "complications, except ectopic pregnancy.",
            )
        )
    for i, extra in enumerate(p.extra_exclusions, start=8):
        excl.append((f"5.{i}", "Additional exclusion", extra))
    for sec, title, text in excl:
        add(sec, title, ClauseCategory.EXCLUSION, text)

    # 6 Claims procedure
    add(
        "6.1",
        "Claim notification",
        ClauseCategory.CLAIMS_PROCEDURE,
        f"""The Insured Person must tell us within {p.notify_hours} hours of an emergency
        admission, and at least 72 hours before a planned admission, by phone, email or the app.""",
        hours=p.notify_hours,
    )
    add(
        "6.2",
        "Documents for a claim",
        ClauseCategory.DOCUMENTS,
        """For a reimbursement claim the Insured Person must send: the completed claim form; the
        discharge summary; the final itemised hospital bill; payment receipts; investigation
        reports; prescriptions; and photo identity proof of the patient. For a cashless claim the
        Hospital sends the discharge summary and the final bill to us directly.""",
        documents=REQUIRED_DOCUMENTS,
    )
    add(
        "6.3",
        "Time limit for reimbursement claims",
        ClauseCategory.CLAIMS_PROCEDURE,
        f"""Documents for a reimbursement claim must reach us within {p.submission_days} days of
        discharge. We may accept a late claim where the delay was for reasons beyond the Insured
        Person's control.""",
        days=p.submission_days,
    )
    add(
        "6.4",
        "Claim assessment",
        ClauseCategory.CLAIMS_PROCEDURE,
        """Every claim is assessed by our claims team. Any decision to pay, part-pay or decline a
        claim is made by an authorised claims officer and is communicated in writing with
        reasons.""",
    )

    # 7 General conditions
    add(
        "7.1",
        "Grace period and lapse",
        ClauseCategory.GENERAL,
        f"""The policy may be renewed within {p.grace_days} days after its end date without losing
        continuity. No cover is available for any event during the grace period. If the policy is
        not renewed within the grace period it lapses, and waiting periods start again.""",
        days=p.grace_days,
    )
    add(
        "7.2",
        "Fraud",
        ClauseCategory.GENERAL,
        """If a claim is fraudulent, or supported by a false declaration or document, all benefits
        under the policy for that claim are forfeited and any amount paid must be repaid.""",
    )
    return out


def build_products() -> list[Product]:
    products = []
    for spec in PRODUCTS:
        versions = [
            WordingVersion(
                product_code=spec.code,
                version=p.version,
                effective_from=p.effective_from,
                effective_to=p.effective_to,
                clauses=build_clauses(spec, p),
            )
            for p in spec.versions
        ]
        products.append(
            Product(
                product_code=spec.code,
                name=spec.name,
                kind=spec.kind,  # type: ignore[arg-type]
                sum_insured_options=spec.sum_insured_options,
                versions=versions,
            )
        )
    return products


def spec_for(code: str) -> ProductSpec:
    return next(s for s in PRODUCTS if s.code == code)


def version_in_force(code: str, when: date) -> VersionParams:
    """The wording in force on a date: effective_from <= when < effective_to."""
    for p in spec_for(code).versions:
        if p.effective_from <= when < p.effective_to:
            return p
    raise ValueError(f"no wording of {code} in force on {when}")


def wording_markdown(product: Product, version: WordingVersion) -> str:
    end = (
        "until replaced"
        if version.effective_to.isoformat() == OPEN_END
        else f"until {version.effective_to.isoformat()} (exclusive)"
    )
    lines = [
        f"# {INSURER}: {product.name} ({product.product_code}) policy wording {version.version}",
        "",
        f"**{SYNTHETIC_MARK}**",
        "",
        f"In force from {version.effective_from.isoformat()} {end}.",
        "",
    ]
    for c in version.clauses:
        lines += [f"## {c.section} {c.title}  `[{c.clause_id}]`", "", c.text, ""]
    return "\n".join(lines)

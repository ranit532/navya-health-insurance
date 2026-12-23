"""Generate the core synthetic dataset. Deterministic for a given seed.

SYNTHETIC - NOT A REAL POLICY OR PERSON.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from faker import Faker

from . import SYNTHETIC_MARK
from .identity import aadhaar, gstin, pan, policy_no
from .models import (
    BillHead,
    BillLine,
    Claim,
    ClaimFlag,
    ClaimTruth,
    Customer,
    Dataset,
    DocumentType,
    Gender,
    Hospital,
    Member,
    Policy,
    Tenant,
)
from .reference import (
    CITIES,
    DIAGNOSES,
    HOSPITAL_PREFIXES,
    HOSPITAL_SUFFIXES,
    PED_CONDITIONS,
    Diagnosis,
)
from .wordings import SPECIFIED_DISEASES, build_products, spec_for, version_in_force

AS_OF = date(2026, 12, 1)
TENANTS = [
    Tenant(tenant_id="t-retail", name="Navya Retail"),
    Tenant(tenant_id="t-bancassurance", name="Navya Partner Bank Channel"),
]
REQUIRED = [d for d in DocumentType]
GENDERS: tuple[Gender, Gender] = ("F", "M")
HEAD_LABELS = {
    "surgeon_fee": "Surgeon fee",
    "anaesthetist_fee": "Anaesthetist fee",
    "ot_charges": "OT charges",
    "medicines": "Medicines and drugs",
    "consumables": "Consumables",
    "investigations": "Laboratory and radiology",
    "doctor_visits": "Consultant visits",
    "nursing": "Nursing charges",
    "implant": "Implant / stent / prosthesis",
}


def months_between(start: date, end: date) -> int:
    m = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        m -= 1
    return m


def age_on(dob: date, when: date) -> int:
    return when.year - dob.year - ((when.month, when.day) < (dob.month, dob.day))


def add_years(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 29 Feb
        return d.replace(year=d.year + n, day=28)


class Generator:
    def __init__(self, seed: int, scale: float = 1.0) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.fake = Faker("en_IN")
        self.fake.seed_instance(seed)
        self.n_customers = max(20, round(500 * scale))
        self.n_policies = max(30, round(800 * scale))
        self.n_extra_policies = max(10, round(420 * scale))
        self.n_claims = max(40, round(1200 * scale))
        self.n_dup = max(3, round(self.n_claims * 0.03))

    # ---------- helpers ----------
    def _date_between(self, a: date, b: date) -> date:
        """Uniform date in [a, b] inclusive."""
        if b <= a:
            return a
        return a + timedelta(days=self.rng.randint(0, (b - a).days))

    def _person(self, gender: str) -> tuple[str, str]:
        first = self.fake.first_name_female() if gender == "F" else self.fake.first_name_male()
        last = self.fake.last_name()
        return first, last

    # ---------- entities ----------
    def hospitals(self) -> list[Hospital]:
        out: list[Hospital] = []
        n = 0
        for city, state, code in CITIES:
            used: set[str] = set()
            for _ in range(self.rng.randint(3, 4)):
                while True:
                    name = (
                        f"{self.rng.choice(HOSPITAL_PREFIXES)} {self.rng.choice(HOSPITAL_SUFFIXES)}"
                    )
                    if name not in used:
                        used.add(name)
                        break
                n += 1
                out.append(
                    Hospital(
                        hospital_id=f"H{n:03d}",
                        name=f"{name}, {city}",
                        city=city,
                        state=state,
                        network=self.rng.random() < 0.7,
                        gstin=gstin(self.rng, code),
                    )
                )
        return out

    def customers(self) -> list[Customer]:
        out: list[Customer] = []
        for i in range(1, self.n_customers + 1):
            gender: Gender = self.rng.choice(GENDERS)
            first, last = self._person(gender)
            dob = self._date_between(date(1944, 1, 1), date(2002, 12, 31))
            city, state, _ = self.rng.choice(CITIES)
            cid = f"C{i:04d}"
            members = [
                Member(
                    member_id=f"{cid}-M1",
                    customer_id=cid,
                    name=f"{first} {last}",
                    relationship="self",
                    gender=gender,
                    dob=dob,
                )
            ]
            age = age_on(dob, AS_OF)
            if 26 <= age <= 70 and self.rng.random() < 0.65:
                sg: Gender = "M" if gender == "F" else "F"
                sf, _ = self._person(sg)
                members.append(
                    Member(
                        member_id=f"{cid}-M{len(members) + 1}",
                        customer_id=cid,
                        name=f"{sf} {last}",
                        relationship="spouse",
                        gender=sg,
                        dob=dob + timedelta(days=self.rng.randint(-1500, 1500)),
                    )
                )
                if age <= 55:
                    for _ in range(self.rng.randint(0, 2)):
                        kg: Gender = self.rng.choice(GENDERS)
                        kf, _ = self._person(kg)
                        kdob = self._date_between(
                            add_years(dob, 24), min(add_years(dob, 40), date(2024, 1, 1))
                        )
                        members.append(
                            Member(
                                member_id=f"{cid}-M{len(members) + 1}",
                                customer_id=cid,
                                name=f"{kf} {last}",
                                relationship="daughter" if kg == "F" else "son",
                                gender=kg,
                                dob=kdob,
                            )
                        )
            out.append(
                Customer(
                    customer_id=cid,
                    tenant_id=TENANTS[0].tenant_id
                    if self.rng.random() < 0.7
                    else TENANTS[1].tenant_id,
                    name=f"{first} {last}",
                    gender=gender,
                    dob=dob,
                    city=city,
                    state=state,
                    phone=f"+91 9{self.rng.randint(100000000, 999999999)}",
                    email=f"{first.lower()}.{last.lower()}{i}@example.invalid",
                    aadhaar=aadhaar(self.rng),
                    pan=pan(self.rng, last),
                    members=members,
                )
            )
        return out

    def _choose_product(self, c: Customer, start: date) -> str:
        if age_on(c.dob, start) >= 60 and self.rng.random() < 0.7:
            return "SEN"
        if len(c.members) >= 2 and self.rng.random() < 0.75:
            return "FAM"
        return "ARO"

    def policies(self, customers: list[Customer]) -> list[Policy]:
        out: list[Policy] = []
        serial = 100000
        extra = set(self.rng.sample(range(len(customers)), self.n_extra_policies))
        for idx, c in enumerate(customers):
            start = self._date_between(date(2021, 6, 1), date(2026, 6, 30))
            product = self._choose_product(c, start)
            spec = spec_for(product)
            si = self.rng.choice(spec.sum_insured_options)
            members = (
                [m.member_id for m in c.members] if product == "FAM" else [c.members[0].member_id]
            )
            ped = (
                self.rng.sample(PED_CONDITIONS, self.rng.randint(1, 2))
                if self.rng.random() < (0.55 if product == "SEN" else 0.25)
                else []
            )
            # many customers have been with us longer than the policies in this extract
            first_inception = (
                start - timedelta(days=self.rng.randint(400, 2200))
                if self.rng.random() < 0.45
                else start
            )
            terms = 2 if idx in extra and len(out) < self.n_policies - (len(customers) - idx) else 1
            for t in range(terms):
                end = add_years(start, 1)
                serial += self.rng.randint(1, 40)
                last = t == terms - 1
                if not last:
                    status = "expired"
                elif end > AS_OF:
                    status = "active"
                else:
                    status = "lapsed" if self.rng.random() < 0.7 else "expired"
                if last and self.rng.random() < 0.01:
                    status = "cancelled"
                age = age_on(c.dob, start)
                premium = int(
                    si * (0.012 + 0.0009 * max(0, age - 25)) * (1.6 if product == "FAM" else 1.0)
                )
                out.append(
                    Policy(
                        policy_id=f"P{len(out) + 1:04d}",
                        policy_no=policy_no(product, start.year, serial),
                        tenant_id=c.tenant_id,
                        customer_id=c.customer_id,
                        product_code=product,
                        sum_insured=si,
                        start_date=start,
                        end_date=end,
                        first_inception=first_inception,
                        status=status,  # type: ignore[arg-type]
                        insured_member_ids=members,
                        pre_existing_diseases=ped,
                        premium_inr=premium // 10 * 10,
                    )
                )
                # next term: renewal (keeps continuity) or a fresh policy after a lapse
                if self.rng.random() < 0.8:
                    start = end
                else:
                    start = end + timedelta(days=self.rng.randint(45, 200))
                    first_inception = start
                if start > AS_OF - timedelta(days=20):
                    break
        return out

    # ---------- claims ----------
    def _diagnosis_for(self, member: Member, policy: Policy, scenario: str, dol: date) -> Diagnosis:
        age = age_on(member.dob, dol)
        pool = list(DIAGNOSES)
        if scenario == "waiting":
            pool = [d for d in pool if d.group in SPECIFIED_DISEASES]
        elif scenario == "ped" and policy.pre_existing_diseases:
            wanted = {f"ped:{p}" for p in policy.pre_existing_diseases}
            matching = [d for d in pool if d.group in wanted]
            pool = matching or pool
        elif scenario == "accident":
            pool = [d for d in pool if d.group == "accident"]
        elif self.rng.random() < 0.6:
            pool = [d for d in pool if d.group in {"general", "maternity"}]
        can_maternity = policy.product_code == "FAM" and member.gender == "F" and 21 <= age <= 42
        pool = [d for d in pool if d.group != "maternity" or can_maternity]
        if age < 45:
            pool = [
                d
                for d in pool
                if d.group not in {"cataract", "benign prostatic hyperplasia", "joint replacement"}
            ] or pool
        if member.gender == "F":
            pool = [d for d in pool if d.group != "benign prostatic hyperplasia"] or pool
        return self.rng.choice(pool)

    def _bill(self, dx: Diagnosis, los: int, room_type: str, rate: int) -> list[BillLine]:
        days = max(los, 1)
        total = int(dx.base_cost * self.rng.uniform(0.8, 1.35))
        lines = [
            BillLine(
                head="icu" if room_type == "icu" else "room_rent",
                description="ICU charges"
                if room_type == "icu"
                else f"Room rent ({room_type.replace('_', ' ')})",
                days=days,
                rate=rate,
                amount=days * rate,
            )
        ]
        rest = max(total - days * rate, 8000)
        weights: dict[BillHead, float] = {
            "surgeon_fee": 0.22,
            "anaesthetist_fee": 0.06,
            "ot_charges": 0.12,
            "medicines": 0.2,
            "consumables": 0.08,
            "investigations": 0.14,
            "doctor_visits": 0.08,
            "nursing": 0.1,
        }
        if dx.procedure.startswith(("Medical management", "IV ", "ICU")):
            weights.update(
                {"surgeon_fee": 0.0, "anaesthetist_fee": 0.0, "ot_charges": 0.0, "medicines": 0.4}
            )
        if (
            "implant" in dx.procedure.lower()
            or "replacement" in dx.procedure.lower()
            or ("stent" in dx.procedure.lower())
        ):
            weights["implant"] = 0.25
        wsum = sum(weights.values())
        for head, w in weights.items():
            if w <= 0:
                continue
            amt = int(rest * w / wsum) // 10 * 10
            if amt:
                lines.append(
                    BillLine(
                        head=head,
                        description=HEAD_LABELS[head],
                        amount=amt,
                    )
                )
        if self.rng.random() < 0.25:
            lines.append(
                BillLine(
                    head="ambulance",
                    description="Road ambulance",
                    amount=self.rng.choice([1500, 2500, 3500, 6000]),
                )
            )
        return lines

    def claims(
        self, customers: list[Customer], policies: list[Policy], hospitals: list[Hospital]
    ) -> list[Claim]:
        cust = {c.customer_id: c for c in customers}
        by_city: dict[str, list[Hospital]] = {}
        for h in hospitals:
            by_city.setdefault(h.city, []).append(h)
        lapsed = [p for p in policies if p.status == "lapsed"]
        young = [p for p in policies if (p.end_date - p.first_inception).days < 700]
        with_ped = [p for p in policies if p.pre_existing_diseases]
        out: list[Claim] = []
        scenarios = (
            ["normal"] * 66
            + ["waiting"] * 8
            + ["lapsed"] * 6
            + ["initial"] * 3
            + ["ped"] * 7
            + ["accident"] * 10
        )
        attempts = 0
        while len(out) < self.n_claims - self.n_dup and attempts < self.n_claims * 20:
            attempts += 1
            scenario = self.rng.choice(scenarios)
            pool = {"lapsed": lapsed, "waiting": young, "initial": young, "ped": with_ped}.get(
                scenario, policies
            )
            if not pool:
                pool = policies
            pol = self.rng.choice(pool)
            c = cust[pol.customer_id]
            member = self.rng.choice(
                [m for m in c.members if m.member_id in pol.insured_member_ids]
            )
            latest = AS_OF - timedelta(days=12)
            if scenario == "lapsed":
                dol = self._date_between(pol.end_date, pol.end_date + timedelta(days=120))
            elif scenario == "initial":
                dol = self._date_between(
                    pol.first_inception, pol.first_inception + timedelta(days=29)
                )
            elif scenario == "waiting":
                dol = self._date_between(
                    max(pol.start_date, pol.first_inception + timedelta(days=31)),
                    pol.end_date - timedelta(days=1),
                )
            else:
                dol = self._date_between(pol.start_date, pol.end_date - timedelta(days=1))
            if dol > latest or dol < date(2021, 6, 1):
                continue
            dx = self._diagnosis_for(member, pol, scenario, dol)
            los = self.rng.randint(*dx.los)
            if los == 0 and not dx.day_care:
                los = 1
            discharge = dol + timedelta(days=los)
            if discharge > latest:
                continue
            hosp_pool = by_city.get(c.city, hospitals)
            if self.rng.random() < 0.1:
                same_state = [h for h in hospitals if h.state == c.state]
                hosp_pool = same_state or hosp_pool
            hosp = self.rng.choice(hosp_pool)
            claim_type = (
                "cashless" if hosp.network and self.rng.random() < 0.65 else ("reimbursement")
            )
            room_type = self.rng.choices(
                ["general_ward", "semi_private", "single_private", "icu"], [30, 30, 30, 10]
            )[0]
            if dx.group.startswith("ped:heart") or "ICU" in dx.procedure:
                room_type = "icu"
            rate = {
                "general_ward": 2500,
                "semi_private": 4500,
                "single_private": self.rng.choice([6500, 8000, 9500, 12000]),
                "icu": self.rng.choice([10000, 14000, 18000]),
            }[room_type]
            lines = self._bill(dx, los, room_type, rate)
            total = sum(line.amount for line in lines)
            if self.rng.random() < 0.05:
                total += self.rng.choice([-1, 1]) * self.rng.randint(1000, 15000)
            submitted = discharge + timedelta(
                days=0
                if claim_type == "cashless"
                else self.rng.choice([*range(1, 25), *range(1, 25), self.rng.randint(31, 70)])
            )
            submitted = min(submitted, AS_OF)
            if claim_type == "cashless":
                docs = [
                    DocumentType.CLAIM_FORM,
                    DocumentType.DISCHARGE_SUMMARY,
                    DocumentType.FINAL_BILL,
                    DocumentType.ID_PROOF,
                    DocumentType.INVESTIGATION_REPORT,
                    DocumentType.PRESCRIPTION,
                    DocumentType.PAYMENT_RECEIPT,
                ]
            else:
                docs = list(REQUIRED)
            if self.rng.random() < 0.08:
                docs.remove(DocumentType.DISCHARGE_SUMMARY)
            if self.rng.random() < 0.15:
                drop = self.rng.choice([d for d in docs if d != DocumentType.DISCHARGE_SUMMARY])
                docs.remove(drop)
            missing = len(docs) < len(REQUIRED)
            status = (
                "documents_pending"
                if missing and self.rng.random() < 0.8
                else self.rng.choices(
                    ["submitted", "under_review", "closed_by_adjuster"], [30, 40, 30]
                )[0]
            )
            rel = member.relationship
            who = "I was" if rel == "self" else f"My {rel} {member.name.split()[0]} was"
            narrative = (
                f"{who} admitted to {hosp.name} on {dol.isoformat()} with {dx.text.lower()} and "
                f"discharged on {discharge.isoformat()}. Treatment: {dx.procedure.lower()}. "
                f"The hospital bill is Rs {total}. I am attaching the documents I have. "
                f"Please register a {claim_type} claim under policy {pol.policy_no}."
            )
            out.append(
                Claim(
                    claim_id=f"CL{len(out) + 1:05d}",
                    tenant_id=pol.tenant_id,
                    policy_id=pol.policy_id,
                    customer_id=pol.customer_id,
                    member_id=member.member_id,
                    hospital_id=hosp.hospital_id,
                    claim_type=claim_type,  # type: ignore[arg-type]
                    admission_date=dol,
                    discharge_date=discharge,
                    date_of_loss=dol,
                    submitted_on=submitted,
                    diagnosis=dx.text,
                    icd10=dx.icd10,
                    procedure=dx.procedure,
                    disease_group=dx.group,
                    is_accident=dx.group == "accident",
                    room_type=room_type,  # type: ignore[arg-type]
                    room_rent_per_day=rate,
                    bill_lines=lines,
                    bill_total=total,
                    documents_submitted=docs,
                    status=status,  # type: ignore[arg-type]
                    narrative=narrative,
                )
            )
        # duplicates: same member, hospital, dates and bill, submitted again a little later
        src_of: dict[int, Claim] = {}
        for src in self.rng.sample(list(out), self.n_dup):
            dup = src.model_copy(
                update={
                    "submitted_on": min(
                        src.submitted_on + timedelta(days=self.rng.randint(3, 20)), AS_OF
                    ),
                    "status": "submitted",
                }
            )
            out.insert(self.rng.randint(out.index(src) + 1, len(out)), dup)
            src_of[id(dup)] = src
        for i, cl in enumerate(out, start=1):
            cl.claim_id = f"CL{i:05d}"
        for cl in out:
            if id(cl) in src_of:
                cl.duplicate_of = src_of[id(cl)].claim_id
        return out


def truth_for(claim: Claim, policy: Policy, member: Member, as_of: date = AS_OF) -> ClaimTruth:
    p = version_in_force(policy.product_code, claim.date_of_loss)
    v = f"{policy.product_code}-{p.version}"
    flags: list[ClaimFlag] = []
    clauses = [f"{v}-2.1"]
    dol = claim.date_of_loss
    if dol < policy.start_date or dol >= policy.end_date:
        flags.append(ClaimFlag.OUTSIDE_POLICY_PERIOD)
        clauses.append(f"{v}-7.1")
        if policy.status == "lapsed" and dol >= policy.end_date:
            flags.append(ClaimFlag.LAPSED_POLICY)
    if not claim.is_accident and dol < policy.first_inception + timedelta(days=p.initial_wait_days):
        flags.append(ClaimFlag.INITIAL_WAITING_PERIOD)
        clauses.append(f"{v}-3.1")
    covered_months = months_between(policy.first_inception, dol)
    if (
        claim.disease_group in SPECIFIED_DISEASES
        and not claim.is_accident
        and covered_months < p.specified_wait_months
    ):
        flags.append(ClaimFlag.WAITING_PERIOD_NOT_SERVED)
        clauses.append(f"{v}-3.2")
    if claim.disease_group.startswith("ped:"):
        cond = claim.disease_group.split(":", 1)[1]
        if cond in policy.pre_existing_diseases and covered_months < p.ped_wait_months:
            flags.append(ClaimFlag.PED_WAITING_NOT_SERVED)
            clauses.append(f"{v}-3.3")
    if claim.disease_group == "maternity":
        clauses.append(f"{v}-2.7")
        if p.maternity_wait_months is not None and covered_months < p.maternity_wait_months:
            flags.append(ClaimFlag.WAITING_PERIOD_NOT_SERVED)
    if claim.disease_group == "cataract":
        clauses.append(f"{v}-4.2")
    cap_pct = p.icu_pct if claim.room_type == "icu" else p.room_rent_pct
    if claim.room_rent_per_day > policy.sum_insured * cap_pct / 100:
        flags.append(ClaimFlag.ROOM_RENT_EXCEEDED)
        clauses.append(f"{v}-4.1")
    entry_age = age_on(member.dob, policy.first_inception)
    if p.co_pay_pct and (p.co_pay_age is None or entry_age >= p.co_pay_age):
        clauses.append(f"{v}-4.3")
    if any(line.head == "ambulance" for line in claim.bill_lines):
        clauses.append(f"{v}-2.5")
    missing = [d for d in REQUIRED if d not in claim.documents_submitted]
    if DocumentType.DISCHARGE_SUMMARY in missing:
        flags.append(ClaimFlag.MISSING_DISCHARGE_SUMMARY)
    if missing:
        flags.append(ClaimFlag.MISSING_DOCUMENTS)
        clauses.append(f"{v}-6.2")
    if claim.bill_total != sum(line.amount for line in claim.bill_lines):
        flags.append(ClaimFlag.BILL_MISMATCH)
    if claim.duplicate_of:
        flags.append(ClaimFlag.DUPLICATE_CLAIM)
    if version_in_force(policy.product_code, as_of).version != p.version:
        flags.append(ClaimFlag.CHANGED_WORDING)
    if (
        claim.claim_type == "reimbursement"
        and (claim.submitted_on - claim.discharge_date).days > p.submission_days
    ):
        flags.append(ClaimFlag.LATE_SUBMISSION)
        clauses.append(f"{v}-6.3")
    return ClaimTruth(
        claim_id=claim.claim_id,
        wording_version=v,
        applicable_clause_ids=list(dict.fromkeys(clauses)),
        missing_documents=missing,
        flags=flags,
    )


def generate(seed: int = 42, scale: float = 1.0) -> Dataset:
    g = Generator(seed, scale)
    products = build_products()
    hospitals = g.hospitals()
    customers = g.customers()
    policies = g.policies(customers)
    claims = g.claims(customers, policies, hospitals)
    pol = {p.policy_id: p for p in policies}
    mem = {m.member_id: m for c in customers for m in c.members}
    truths = [truth_for(c, pol[c.policy_id], mem[c.member_id]) for c in claims]
    return Dataset(
        seed=seed,
        as_of=AS_OF,
        synthetic_mark=SYNTHETIC_MARK,
        tenants=TENANTS,
        products=products,
        customers=customers,
        policies=policies,
        hospitals=hospitals,
        claims=claims,
        truths=truths,
    )

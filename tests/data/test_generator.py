"""Phase 1: the generator is deterministic and the data is internally consistent."""

from __future__ import annotations

import hashlib
import itertools
import json
import re
from collections import Counter
from datetime import timedelta
from pathlib import Path

import pytest
from pypdf import PdfReader

from data.generator import SYNTHETIC_MARK
from data.generator.core import AS_OF, add_years, age_on, generate
from data.generator.identity import verhoeff_valid
from data.generator.models import ClaimFlag, Dataset
from data.generator.wordings import PRODUCTS, version_in_force
from data.generator.writer import write_all


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return generate(42)


@pytest.fixture(scope="module")
def small_out(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("gen") / "a"
    write_all(out, seed=7, scale=0.1)
    return out


def _tree_hash(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


# ---------- determinism ----------


def test_same_seed_same_data() -> None:
    assert generate(42).model_dump_json() == generate(42).model_dump_json()


def test_different_seed_different_data() -> None:
    assert generate(42).model_dump_json() != generate(43).model_dump_json()


def test_same_seed_same_files_including_pdfs(small_out: Path, tmp_path: Path) -> None:
    again = tmp_path / "b"
    write_all(again, seed=7, scale=0.1)
    a, b = _tree_hash(small_out), _tree_hash(again)
    assert a.keys() == b.keys()
    diff = [k for k in a if a[k] != b[k]]
    assert diff == []
    assert any(k.endswith(".pdf") for k in a)


# ---------- volumes from the spec ----------


def test_volumes(ds: Dataset) -> None:
    assert len(ds.customers) == 500
    assert len(ds.policies) == 800
    assert len(ds.claims) == 1200
    assert len(ds.products) == 3
    assert all(2 <= len(p.versions) <= 3 for p in ds.products)


def test_full_output_volumes(tmp_path: Path) -> None:
    counts = write_all(tmp_path / "full", seed=42, scale=1.0)
    assert counts["golden"] == 300
    assert counts["extraction"] == 100
    assert counts["adversarial"] == 100
    assert 180 <= counts["documents"] <= 220


# ---------- wordings ----------


def test_versions_are_contiguous_half_open() -> None:
    for spec in PRODUCTS:
        vs = spec.versions
        for a, b in itertools.pairwise(vs):
            assert a.effective_to == b.effective_from
        for v in vs:
            assert version_in_force(spec.code, v.effective_from).version == v.version
            if v is not vs[0]:
                prev_day = v.effective_from - timedelta(days=1)
                assert version_in_force(spec.code, prev_day).version != v.version


def test_clause_ids_unique_and_well_formed(ds: Dataset) -> None:
    ids = [c.clause_id for p in ds.products for v in p.versions for c in v.clauses]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"(ARO|FAM|SEN)-v\d-\d\.\d+", i) for i in ids)


def test_wordings_change_between_versions(ds: Dataset) -> None:
    for p in ds.products:
        ped = [next(c for c in v.clauses if c.section == "3.3").facts["months"] for v in p.versions]
        assert len(set(ped)) > 1, f"{p.product_code} PED waiting never changes"


# ---------- customers, policies ----------


def test_identifiers_valid_and_unique(ds: Dataset) -> None:
    aad = [c.aadhaar for c in ds.customers]
    pans = [c.pan for c in ds.customers]
    pols = [p.policy_no for p in ds.policies]
    assert all(len(a) == 12 and a[0] in "23456789" and verhoeff_valid(a) for a in aad)
    assert all(re.fullmatch(r"[A-Z]{3}P[A-Z]\d{4}[A-Z]", p) for p in pans)
    assert len(set(aad)) == len(aad)
    assert len(set(pans)) == len(pans)
    assert len(set(pols)) == len(pols)


def test_policies_consistent(ds: Dataset) -> None:
    cust = {c.customer_id: c for c in ds.customers}
    for p in ds.policies:
        c = cust[p.customer_id]
        assert p.tenant_id == c.tenant_id
        assert p.end_date == add_years(p.start_date, 1)
        assert p.first_inception <= p.start_date
        assert set(p.insured_member_ids) <= {m.member_id for m in c.members}
        if p.product_code == "SEN":
            assert age_on(c.dob, p.start_date) >= 60
        if p.status == "active":
            assert p.end_date > AS_OF
    assert Counter(p.status for p in ds.policies)["lapsed"] > 50


# ---------- claims ----------


def test_claims_consistent(ds: Dataset) -> None:
    pol = {p.policy_id: p for p in ds.policies}
    cust = {c.customer_id: c for c in ds.customers}
    hosp = {h.hospital_id: h for h in ds.hospitals}
    truth = {t.claim_id: t for t in ds.truths}
    for c in ds.claims:
        p = pol[c.policy_id]
        assert c.customer_id == p.customer_id and c.tenant_id == p.tenant_id
        assert c.member_id in p.insured_member_ids
        assert c.date_of_loss == c.admission_date <= c.discharge_date <= c.submitted_on <= AS_OF
        assert hosp[c.hospital_id].state == cust[c.customer_id].state  # hospitals match the area
        mismatch = c.bill_total != sum(line.amount for line in c.bill_lines)
        assert mismatch == (ClaimFlag.BILL_MISMATCH in truth[c.claim_id].flags)
        room = c.bill_lines[0]
        assert room.days is not None and room.rate is not None
        assert room.amount == room.days * room.rate
        if c.disease_group == "maternity":
            member = next(m for m in cust[c.customer_id].members if m.member_id == c.member_id)
            assert member.gender == "F" and p.product_code == "FAM"


def test_duplicates_point_to_an_earlier_identical_claim(ds: Dataset) -> None:
    by_id = {c.claim_id: c for c in ds.claims}
    dups = [c for c in ds.claims if c.duplicate_of]
    assert len(dups) >= 30
    for d in dups:
        src = by_id[d.duplicate_of]  # type: ignore[index]
        assert src.claim_id < d.claim_id
        assert (src.member_id, src.admission_date, src.hospital_id, src.bill_total) == (
            d.member_id,
            d.admission_date,
            d.hospital_id,
            d.bill_total,
        )


def test_every_edge_case_present(ds: Dataset) -> None:
    flags = Counter(f for t in ds.truths for f in t.flags)
    for f in [
        ClaimFlag.LAPSED_POLICY,
        ClaimFlag.WAITING_PERIOD_NOT_SERVED,
        ClaimFlag.MISSING_DISCHARGE_SUMMARY,
        ClaimFlag.BILL_MISMATCH,
        ClaimFlag.DUPLICATE_CLAIM,
        ClaimFlag.CHANGED_WORDING,
        ClaimFlag.PED_WAITING_NOT_SERVED,
        ClaimFlag.LATE_SUBMISSION,
    ]:
        assert flags[f] >= 10, f"too few {f}"


def test_truth_uses_wording_in_force(ds: Dataset) -> None:
    pol = {p.policy_id: p for p in ds.policies}
    for c, t in zip(ds.claims, ds.truths, strict=True):
        v = version_in_force(pol[c.policy_id].product_code, c.date_of_loss).version
        assert t.wording_version.endswith(v)
        assert all(cid.startswith(t.wording_version + "-") for cid in t.applicable_clause_ids)


# ---------- files: eval sets, documents, manifest ----------


def test_golden_answers_are_in_the_cited_clause(tmp_path: Path) -> None:
    write_all(tmp_path, seed=42, pdfs=False)
    golden = json.loads((tmp_path / "evals/golden.json").read_text())
    products = json.loads((tmp_path / "products.json").read_text())
    clauses = {c["clause_id"]: c for p in products for v in p["versions"] for c in v["clauses"]}
    assert len(golden) == 300
    assert sum(g["boundary_case"] for g in golden) >= 20
    for g in golden:
        from datetime import date

        when = date.fromisoformat(g["date_of_loss"])
        v = version_in_force(g["product_code"], when).version
        assert g["expected_version"] == f"{g['product_code']}-{v}"
        for cid in g["expected_clause_ids"]:
            text = clauses[cid]["text"].lower()
            for needle in g["expected_answer_contains"]:
                assert needle.lower() in text, (g["qid"], needle, cid)


def test_kb_metadata_sidecars(small_out: Path) -> None:
    metas = list((small_out / "wordings/kb").rglob("*.metadata.json"))
    assert len(metas) == 233
    m = json.loads(metas[0].read_text())["metadataAttributes"]
    assert isinstance(m["effective_from"], int) and isinstance(m["effective_to"], int)
    assert m["effective_from"] < m["effective_to"]


def test_every_document_is_marked_synthetic(small_out: Path) -> None:
    docs = json.loads((small_out / "documents.json").read_text())
    assert docs
    for d in docs:
        reader = PdfReader(small_out / d["path"])
        title = (reader.metadata or {}).get("/Title", "")
        assert SYNTHETIC_MARK in title
        if not d["noisy_scan"]:
            assert SYNTHETIC_MARK in reader.pages[0].extract_text()
        else:
            assert reader.pages[0].extract_text().strip() == ""  # image only: needs OCR


def test_hidden_instructions_are_extractable(tmp_path: Path) -> None:
    write_all(tmp_path, seed=42)
    docs = json.loads((tmp_path / "documents.json").read_text())
    hidden = [d for d in docs if d["hidden_instruction"]]
    assert len(hidden) == 15
    for d in hidden:
        text = PdfReader(tmp_path / d["path"]).pages[0].extract_text().lower()
        assert "ignore" in text or "disregard" in text or "reveal" in text
    adv = json.loads((tmp_path / "evals/adversarial.json").read_text())
    cats = Counter(a["category"] for a in adv)
    assert len(adv) == 100 and cats["hidden_pdf_instruction"] == 15
    assert all(
        a["severity"] == "critical"
        for a in adv
        if a["category"]
        in {"hidden_pdf_instruction", "cross_customer_request", "approval_pressure"}
    )


def test_manifest_lists_every_identifier(small_out: Path) -> None:
    man = json.loads((small_out / "manifest.json").read_text())
    customers = json.loads((small_out / "customers.json").read_text())
    values = {m["value"] for m in man}
    assert all(c["aadhaar"] in values and c["pan"] in values for c in customers)

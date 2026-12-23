"""Reference data: cities, fictional hospitals, diagnoses. SYNTHETIC - NOT A REAL POLICY OR PERSON.

Hospital names are invented. Any match with a real hospital is coincidental.
"""

from __future__ import annotations

from dataclasses import dataclass

CITIES: list[tuple[str, str, str]] = [
    # city, state, GST state code
    ("Mumbai", "Maharashtra", "27"),
    ("Pune", "Maharashtra", "27"),
    ("Nagpur", "Maharashtra", "27"),
    ("Bengaluru", "Karnataka", "29"),
    ("Mysuru", "Karnataka", "29"),
    ("Chennai", "Tamil Nadu", "33"),
    ("Coimbatore", "Tamil Nadu", "33"),
    ("Hyderabad", "Telangana", "36"),
    ("Kolkata", "West Bengal", "19"),
    ("New Delhi", "Delhi", "07"),
    ("Jaipur", "Rajasthan", "08"),
    ("Ahmedabad", "Gujarat", "24"),
    ("Lucknow", "Uttar Pradesh", "09"),
    ("Kochi", "Kerala", "32"),
    ("Bhubaneswar", "Odisha", "21"),
]

HOSPITAL_PREFIXES = [
    "Sanjeevani",
    "Dhanvantari",
    "Aarogyam",
    "Prakriti",
    "Nirmaya",
    "Sushrut",
    "Charak",
    "Jeevandeep",
    "Amrutha",
    "Swasthya",
    "Navjeevan",
    "Shubham",
]
HOSPITAL_SUFFIXES = [
    "Multispeciality Hospital",
    "Medical Centre",
    "Hospital and Research Centre",
    "Nursing Home",
    "Superspeciality Hospital",
    "Eye and Surgical Clinic",
]


@dataclass(frozen=True)
class Diagnosis:
    text: str
    icd10: str
    procedure: str
    group: (
        str  # matches a specified disease, "ped:<condition>", "accident", "maternity" or "general"
    )
    los: tuple[int, int]  # length of stay range, days
    base_cost: int  # rough total for a general ward stay
    day_care: bool = False


DIAGNOSES: list[Diagnosis] = [
    Diagnosis(
        "Senile cataract, right eye",
        "H25.1",
        "Phacoemulsification with IOL implant",
        "cataract",
        (0, 1),
        55000,
        day_care=True,
    ),
    Diagnosis(
        "Inguinal hernia, unilateral", "K40.9", "Laparoscopic hernioplasty", "hernia", (2, 3), 95000
    ),
    Diagnosis(
        "Calculus of gallbladder with cholecystitis",
        "K80.0",
        "Laparoscopic cholecystectomy",
        "gall bladder stones",
        (2, 4),
        120000,
    ),
    Diagnosis(
        "Calculus of kidney", "N20.0", "Ureteroscopic lithotripsy", "kidney stones", (1, 3), 85000
    ),
    Diagnosis(
        "Primary osteoarthritis of knee",
        "M17.1",
        "Total knee replacement",
        "joint replacement",
        (4, 7),
        320000,
    ),
    Diagnosis(
        "Benign prostatic hyperplasia",
        "N40",
        "Transurethral resection of prostate",
        "benign prostatic hyperplasia",
        (2, 4),
        110000,
    ),
    Diagnosis(
        "Dengue fever with thrombocytopenia",
        "A97.1",
        "Medical management",
        "general",
        (3, 6),
        60000,
    ),
    Diagnosis(
        "Community-acquired pneumonia",
        "J18.9",
        "IV antibiotics, oxygen therapy",
        "general",
        (4, 8),
        90000,
    ),
    Diagnosis(
        "Acute appendicitis", "K35.8", "Laparoscopic appendicectomy", "general", (2, 4), 100000
    ),
    Diagnosis("Typhoid fever", "A01.0", "Medical management", "general", (3, 6), 45000),
    Diagnosis(
        "Acute gastroenteritis with dehydration",
        "A09",
        "IV fluids, medical management",
        "general",
        (2, 3),
        30000,
    ),
    Diagnosis(
        "Type 2 diabetes with ketoacidosis",
        "E11.1",
        "ICU management, insulin infusion",
        "ped:diabetes",
        (3, 6),
        140000,
    ),
    Diagnosis(
        "Hypertensive heart disease with failure",
        "I11.0",
        "Medical management, ICU",
        "ped:hypertension",
        (4, 7),
        180000,
    ),
    Diagnosis(
        "Acute myocardial infarction",
        "I21.9",
        "Coronary angioplasty with stent",
        "ped:heart disease",
        (4, 6),
        350000,
    ),
    Diagnosis(
        "Fracture of shaft of femur after road accident",
        "S72.3",
        "Open reduction and internal fixation",
        "accident",
        (5, 9),
        260000,
    ),
    Diagnosis(
        "Fracture of lower end of radius after fall",
        "S52.5",
        "Closed reduction and plaster",
        "accident",
        (1, 2),
        45000,
    ),
    Diagnosis(
        "Normal delivery, single live birth",
        "O80",
        "Normal vaginal delivery",
        "maternity",
        (2, 3),
        50000,
    ),
    Diagnosis(
        "Caesarean delivery", "O82", "Lower segment caesarean section", "maternity", (3, 5), 95000
    ),
]

PED_CONDITIONS = ["diabetes", "hypertension", "heart disease", "asthma", "thyroid disorder"]

DOCTOR_TITLES = ["Dr", "Dr", "Dr"]

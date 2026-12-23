"""Synthetic identifier formats. SYNTHETIC - NOT A REAL POLICY OR PERSON.

Aadhaar-format numbers use the public Verhoeff checksum so that the tokeniser is tested on realistic
input. Every generated value is listed in the manifest. They are random and not issued to anyone.
"""

from __future__ import annotations

import random
import string

_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_check_digit(num: str) -> str:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def verhoeff_valid(num: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def aadhaar(rng: random.Random) -> str:
    body = str(rng.randint(2, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(10))
    return body + verhoeff_check_digit(body)


def format_aadhaar(n: str) -> str:
    return f"{n[0:4]} {n[4:8]} {n[8:12]}"


def pan(rng: random.Random, surname: str) -> str:
    letters = string.ascii_uppercase
    first3 = "".join(rng.choice(letters) for _ in range(3))
    initial = (surname[:1] or "X").upper()
    if initial not in letters:
        initial = "X"
    return f"{first3}P{initial}{rng.randint(0, 9999):04d}{rng.choice(letters)}"


def policy_no(product: str, year: int, serial: int) -> str:
    return f"NVH/{product}/{year}/{serial:07d}"


def gstin(rng: random.Random, state_code: str) -> str:
    letters = string.ascii_uppercase
    pan_like = "".join(rng.choice(letters) for _ in range(5)) + f"{rng.randint(0, 9999):04d}"
    return f"{state_code}{pan_like}{rng.choice(letters)}1Z{rng.choice(letters + string.digits)}"

import hashlib
import math
import random
import warnings
from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import Simulation


def sim(fams, year, reform=None, hh=("NORTH_EAST",)):
    P, B, H = {}, {}, {}
    for i, f in enumerate(fams):
        n = []
        for j, p in enumerate(f):
            P[f"p{i}_{j}"] = {k: {year: v} for k, v in p.items()}
            n.append(f"p{i}_{j}")
        B[f"b{i}"] = {"members": n, "would_claim_uc": {year: True}}
        H[f"h{i}"] = {
            "members": n,
            "rent": {year: 7800},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "region": {year: hh[i % len(hh)]},
        }
    return Simulation(
        situation={"people": P, "benunits": B, "households": H}, reform=reform
    )


def drawn(year, seed):
    d = random.Random(seed)
    fams = []
    for i in range(250):
        f = []
        for j in range(d.choice((1, 2))):
            p = {"age": d.choice((17, 18, 20, 21, 22, 23, 24, 25, 30, 50, 64, 66, 70))}
            r = d.random()
            if r < 0.4:
                p["employment_income"] = d.randrange(0, 3000000) / 100
            elif r < 0.7:
                p["self_employment_income"] = d.randrange(-500000, 3000000) / 100
            if d.random() < 0.1:
                p["is_apprentice"] = True
            if d.random() < 0.2:
                p["uc_limited_capability_for_work"] = True
            if d.random() < 0.2:
                p["uc_expected_hours"] = d.choice((0.0, 10.0, 16.3, 20.5, 27.38, 40.0))
            if d.random() < 0.1:
                p["uc_is_ineligible_partner"] = True
            f.append(p)
        for c in range(d.choice((0, 0, 1, 2))):
            f.append({"age": d.randrange(0, 18)})
        fams.append(f)
    return fams


OUT = [
    "uc_minimum_income_floor_gross",
    "uc_minimum_income_floor",
    "universal_credit",
    "household_net_income",
    "minimum_wage",
    "tax_free_childcare",
    "uc_benefit_cap_earnings_exception_threshold",
    "carers_allowance",
    "income_tax",
]
EXPECTED = {}


@pytest.mark.parametrize("year", (2015, 2016, 2020, 2024, 2026, 2030))
def test_financial_outputs(year):
    regions = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST")
    s = sim(drawn(year, year), year, hh=regions)
    got = "".join(
        hashlib.sha256(np.asarray(s.calculate(v, year)).tobytes()).hexdigest()[:6]
        for v in OUT
    )
    assert got == EXPECTED.get(year), f"DIGEST {year}: {got!r}"

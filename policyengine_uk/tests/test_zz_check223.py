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


CASES = [
    (2015, {"age": 30, "employment_income": 11830}, "LIGHT_TOUCH"),
    (2015, {"age": 20, "is_apprentice": True, "employment_income": 4300}, "LIGHT_TOUCH"),
    (2016, {"age": 22, "employment_income": 12192}, "LIGHT_TOUCH"),
    (2016, {"age": 20, "is_apprentice": True, "employment_income": 5200}, "LIGHT_TOUCH"),
    (2023, {"age": 30, "uc_expected_hours": 16.3, "employment_income": 8820}, "NO_REQUIREMENTS"),
    (2026, {"age": 30, "uc_expected_hours": 27.38, "employment_income": 18084}, "NO_REQUIREMENTS"),
    (2026, {"age": 30, "employment_income": 15000}, "LIGHT_TOUCH"),
]


def name(x):
    return str(x).split(".")[-1]


def test_report():
    out = []
    for year, p, g in CASES:
        s = sim([[p]], year)
        uc = round(float(s.calculate("universal_credit", year)[0]), 2)
        out.append((year, uc, name(s.calculate("uc_work_related_group", year)[0]), g))
    # Fails on purpose, to print what it got.
    raise ValueError("REPORT " + repr(out))


@pytest.mark.parametrize("region", ("SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"))
def test_mixed(region):
    for year, p, g in CASES:
        fams = [
            [p],
            [{"age": 30, "employment_income": 0}],
            [{"age": 30, "self_employment_income": -5000.0, "employment_income": 3000}],
            [{"age": 25, "uc_expected_hours": 0.0, "employment_income": 0}],
            [{"age": 45, "employment_income": 100}, {"age": 44, "employment_income": 200}],
        ]
        for f in fams:
            for q in f:
                q.setdefault("uc_expected_hours", 35.0)
        s = sim(fams, year, hh=(region,))
        got = [name(x) for x in s.calculate("uc_work_related_group", year)]
        assert got[0] == g, (region, year, got)
        assert {got[1], got[2], got[4], got[5]} == {"ALL_REQUIREMENTS"}, (region, year, got)


@pytest.mark.parametrize("year", (2015, 2023, 2026))
def test_hours_for_one_person_only(year):
    fams = [[{"age": 30, "uc_expected_hours": 16.3}], [{"age": 30}], [{"age": 40}, {"age": 41}]]
    s = sim(fams, year)
    got = [name(x) for x in s.calculate("uc_work_related_group", year)]
    assert got == ["ALL_REQUIREMENTS"] * 4, got


A4 = "gov.hmrc.minimum_wage.non_apprentice[4].amount"
A2 = "gov.hmrc.minimum_wage.non_apprentice[2].amount"
AP = "gov.hmrc.minimum_wage.apprentice"
T4 = "gov.hmrc.minimum_wage.non_apprentice[4].threshold"


def thr(year, reform, age=30, **kw):
    """The smallest whole pounds a month that meet the threshold."""
    fams = [
        [dict(age=age, employment_income=12.0 * k, is_uc_claimant=True, **kw)]
        for k in range(3500)
    ]
    met = np.asarray(
        sim(fams, year, reform).calculate("uc_meets_earnings_threshold", year)
    )
    return int(np.argmax(met)) if met.any() else None


def m(rate, hours=35):
    return math.floor(Fraction(str(rate)) * hours * 52 / 12)


APPR = {"age": 20, "is_apprentice": True}
REFORMS = {
    "1 jan": ((2016, {A4: {"2016-01-01": 9.0}}), {}, m(9)),
    "month key": ((2016, {A4: {"2016-01": 9.0}}), {}, m(9)),
    "22 beside 25+ key": ((2016, {A4: {"2016-01-01": 9.0}}), {"age": 22}, m("6.95")),
    "scalar": ((2026, {A4: 15.0}), {}, m(15)),
    "scalar starts 2023": ((2016, {A4: 15.0}), {}, m("7.20")),
    # From 2029 the model takes 0.16% off everyone's pay (salary sacrifice cap).
    "2030 law": ((2030, None), {}, 2162),
    "2030 reform": ((2030, {A4: {"2030": 20.0}}), {}, 3038),
    "2031 after it": ((2031, {A4: {"2030": 20.0}}), {}, 2221),
    "zero wage": ((2026, {A4: {"2026": 0.0}}), {}, 0),
    "apprentice year": ((2016, {AP: {"2016": 5.0}}), APPR, m(5, 30)),
    "apprentice oct": ((2016, {AP: {"2016-10-01.2017-03-31": 5.0}}), APPR, m(5, 30)),
    "apprentice 1 jan": ((2015, {AP: {"2015-01-01": 5.0}}), APPR, 650),
    "age limit": ((2016, {T4: {"2016": 40}}), {}, m("6.95")),
    "no october rise": ((2016, {A2: {"2016-10-01.2017-03-31": 6.7}}), {"age": 22}, m("6.70")),
}


@pytest.mark.parametrize("key", REFORMS)
def test_reforms(key):
    args, kw, want = REFORMS[key]
    warnings.simplefilter("ignore")
    assert thr(*args, **kw) == want

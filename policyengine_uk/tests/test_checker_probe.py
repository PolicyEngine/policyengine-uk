"""Throwaway household checks."""

import numpy as np
import pytest

from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

HB = "housing_benefit_applicable_income"
IS = "income_support_applicable_income"
OUT = (HB, IS, "housing_benefit")
R = "employment_income_tax_paid"


def fam(name, people, *, year, region="LONDON", benunit=None, rent=10_400):
    names = [f"{name}_{p}" for p in people]
    return dict(
        people={
            f"{name}_{p}": {k: {year: v} for k, v in i.items()} for p, i in people.items()
        },
        benunits={
            f"{name}_bu": {
                "members": names,
                "would_claim_uc": {year: False},
                **{k: {year: v} for k, v in (benunit or {}).items()},
            }
        },
        households={
            f"{name}_hh": {
                "members": names,
                "region": {year: region},
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "rent": {year: rent},
            }
        },
    )


def join(fams):
    s = dict(people={}, benunits={}, households={})
    for f in fams:
        for k in s:
            s[k].update(f[k])
    return s


def run(fams, year, **kw):
    sim = Simulation(situation=join(fams), **kw)
    return {v: np.asarray(sim.calculate(v, year), dtype=float) for v in OUT}


BASE = {"age": 60, "employment_income": 17_570, "weekly_hours": 25, "housing_benefit_reported": 3_000}
W = {**BASE, R: 800}
P = {**W, "age": 70}
NOPC = {"would_claim_pc": False}
TRUST = {"miscellaneous_income": 2_000, "part_2_capital_income": 2_000, "part_2_capital_value": 9_000}


def cases(year):
    return {
        "plain": fam("a", {"w": W}, year=year),
        "trust": fam("b", {"w": {**W, **TRUST}}, year=year),
        "scs": fam("c", {"w": {**W, "employment_income": 9_500, R: 0, "care_hours": 40}}, year=year, region="SCOTLAND"),
        "scs0": fam("c0", {"w": {**W, "employment_income": 9_500, R: 0, "care_hours": 40, "scottish_carer_supplement": 0}}, year=year, region="SCOTLAND"),
        "rent1": fam("d", {"w": {**P, "property_income": 1_000, "property_rental_income": 1_000, "part_2_capital_income": 1_000, "part_2_capital_value": 12_000}}, year=year, benunit=NOPC),
        "rent2": fam("e", {"w": {**P, "property_income": 2_000, "property_rental_income": 2_000, "part_2_capital_income": 1_000, "part_2_capital_value": 12_000}}, year=year, benunit=NOPC),
        "eq-1": fam("f", {"w": {**BASE, "employment_income": 250, "weekly_hours": 0.4, "private_pension_income": 18_000}}, year=year),
        "eq0": fam("g", {"w": {**BASE, "employment_income": 250, "weekly_hours": 0.4, "private_pension_income": 18_000, R: 0}}, year=year),
        "div1010": fam("h", {"w": {**W, "dividend_income": 700, R: 1_010}}, year=year),
        "div1000": fam("i", {"w": {**W, "dividend_income": 700, R: 1_000}}, year=year),
        "int": fam("j", {"w": {**W, "savings_interest_income": 1}}, year=year),
        "pen2000": fam("k", {"w": {**W, "private_pension_income": 2_000}}, year=year),
        "small": fam("l", {"w": {**BASE, "employment_income": 260, "weekly_hours": 0.4, "private_pension_income": 15_340, R: 52}}, year=year),
        # Counted miscellaneous trust income at pension age, wholly and partly.
        "pmisc": fam("m", {"w": {**P, "miscellaneous_income": 2_000, "part_2_capital_income": 2_000, "part_2_capital_value": 12_000}}, year=year, benunit=NOPC),
        "pmisc9": fam("n", {"w": {**P, "miscellaneous_income": 2_000, "part_2_capital_income": 2_000, "part_2_capital_value": 9_000}}, year=year, benunit=NOPC),
        "pint": fam("o", {"w": {**P, "savings_interest_income": 5_000, "part_2_capital_income": 2_500, "part_2_capital_value": 12_000}}, year=year, benunit=NOPC),
        "pother": fam("p", {"w": {**P, "other_investment_income": 5_000, "part_2_capital_income": 5_000, "part_2_capital_value": 12_000}}, year=year, benunit=NOPC),
        # A home let to a sub-tenant beside counted trust rent.
        "psub": fam("q", {"w": {**P, "sublet_income": 8_500, "property_income": 2_000, "property_rental_income": 2_000, "part_2_capital_income": 2_000, "part_2_capital_value": 12_000}}, year=year, benunit=NOPC),
        "nogap": fam("r", {"w": BASE}, year=year),
        "trust_noreport": fam("s", {"w": {**BASE, **TRUST}}, year=year),
        "ni": fam("t", {"w": {**W, **TRUST}}, year=year, region="NORTHERN_IRELAND"),
        "wales": fam("u", {"w": {**W, **TRUST}}, year=year, region="WALES"),
        "couple": fam("v", {"w": {**W, **TRUST}, "q": {"age": 60, "private_pension_income": 14_000}}, year=year, benunit={"is_married": True}),
        "couple0": fam("x", {"w": W, "q": {"age": 60, "private_pension_income": 14_000}}, year=year, benunit={"is_married": True}),
        "couple2": fam("y", {"w": {**W, **TRUST}, "q": {**W, "employment_income": 14_570, R: 300, "private_pension_income": 1_000}}, year=year, benunit={"is_married": True}),
        "couple20": fam("z", {"w": W, "q": {**W, "employment_income": 14_570, R: 300, "private_pension_income": 1_000}}, year=year, benunit={"is_married": True}),
    }


@pytest.mark.parametrize("year", [2024, 2026])
def test_print(year):
    c = cases(year)
    joint = run(list(c.values()), year)
    lines = []
    for i, (n, f) in enumerate(c.items()):
        one = run([f], year)
        a = [float(one[v][0]) for v in OUT]
        b = [float(joint[v][i]) for v in OUT]
        flag = "" if np.allclose(a, b, atol=0.02) else f" JOINT {np.round(b, 2)}"
        lines.append(f"{n}: " + " ".join(f"{x:.2f}" for x in a) + flag)
    raise AssertionError(f"PROBE {year} | " + "\nPROBE ".join(lines))


@pytest.mark.parametrize("year,region", [(2024, "LONDON"), (2025, "SCOTLAND"), (2022, "WALES"), (2027, "SCOTLAND")])
def test_income_left_out_changes_nothing(year, region):
    rng = np.random.default_rng(year)
    plain, extra = [], []
    kinds = []
    for i in range(120):
        pay = float(rng.choice([260, 5_000, 12_570, 14_876, 17_570, 26_561, 43_662, 50_270, 60_000]))
        person = {
            **BASE,
            "employment_income": pay,
            R: float(rng.choice([0, 1, 500, pay * 0.2, pay * 0.4])),
            "private_pension_income": float(rng.choice([0, 1, 2_000, 12_570, 40_000])),
        }
        if rng.random() < 0.4:
            odd = float(rng.choice([1, 999, 1_000, 1_001, 1_500, 3_000]))
            person.update(miscellaneous_income=odd, income_not_otherwise_charged=odd)
        if rng.random() < 0.3:
            person["sublet_income"] = float(rng.choice([7_500, 8_500, 12_000]))
        more = dict(person)
        kind = int(rng.integers(0, 5))
        amount = float(rng.choice([1, 999, 1_000, 1_001, 2_000, 12_345, 60_000]))
        if kind == 0:
            more["dividend_income"] = amount
        elif kind == 1:
            more["savings_interest_income"] = amount
        elif kind == 2:
            more.update(property_income=amount, property_rental_income=amount * float(rng.choice([1, 1.5])))
        elif kind == 3:
            more["miscellaneous_income"] = person.get("miscellaneous_income", 0) + amount
            more.update(part_2_capital_income=amount, part_2_capital_income_source="MISCELLANEOUS_INCOME")
        else:
            more.update(property_income=amount, property_rental_income=amount, property_finance_costs=amount)
        kinds.append((kind, amount, person))
        plain.append(fam(f"h{i}", {"w": person}, year=year, region=region))
        extra.append(fam(f"h{i}", {"w": more}, year=year, region=region))
    a, b = run(plain, year), run(extra, year)
    bad = [
        (v, k, float(a[v][i]), float(b[v][i]))
        for v in (HB, IS)
        for i, k in enumerate(kinds)
        if abs(a[v][i] - b[v][i]) > 0.05
    ]
    assert not bad, f"PROBE {len(bad)} of 240: " + "\n".join(map(str, bad[:8]))


def test_reform_and_zero_reports():
    year = 2024
    lines = []
    for name, change in {
        "pa15000": {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2024-01-01.2030-12-31": 15_000}},
        "ta0": {"gov.hmrc.income_tax.allowances.trading_allowance": {"2024-01-01.2030-12-31": 0}},
        "prop0": {"gov.hmrc.income_tax.allowances.property_allowance": {"2024-01-01.2030-12-31": 0}},
    }.items():
        reform = Reform.from_dict(change, country_id="uk")
        c = cases(year)
        keep = ["plain", "trust", "rent1", "rent2", "pmisc", "pmisc9", "couple", "couple0"]
        r = run([c[k] for k in keep], year, reform=reform)
        lines.append(name + " " + " ".join(f"{k}={r[HB][i]:.2f}/{r[IS][i]:.2f}" for i, k in enumerate(keep)))
    raise AssertionError("PROBE " + "\nPROBE ".join(lines))

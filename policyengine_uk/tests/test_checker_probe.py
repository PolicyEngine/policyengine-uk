"""Throwaway household checks."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    EXPANDED,
    FULL_TRANSFER_ALL,
    NEUTRAL,
    changes,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

T = "income_tax_before_winter_fuel_payment_charge"
D = "council_tax_reduction_tax_deduction"
O = "council_tax_reduction_income_tax_on_other_counted_income"
A = "council_tax_reduction"


def sim_of(cases, year, reform=None, supplied=None):
    s = dict(people={}, benunits={}, households={})
    for i, case in enumerate(cases):
        people, region = case
        names = [f"p{i}_{k}" for k in range(len(people))]
        for n, p in zip(names, people):
            s["people"][n] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{i}"] = {"members": names, "is_married": {year: len(people) == 2}, "would_claim_pc": {year: False}, "would_claim_uc": {year: False}}
        s["households"][f"h{i}"] = {"members": names, "region": {year: region}, "council_tax": {year: 2_000}}
    sim = Simulation(situation=s, reform=reform) if reform else Simulation(situation=s)
    for name, v in (supplied or {}).items():
        sim.set_input(name, year, v)
    return sim


def test_figures():
    lines = []

    def show(label, *a, **k):
        sim = sim_of(*a, **k)
        year = a[1]
        lines.append(f"{label}: " + " ".join(f"{v}={np.round(np.asarray(sim.calculate(v, year), dtype=float), 2).tolist()}" for v in (T, O, D, A)))

    one = {"age": 70, "state_pension": 13_036, "employment_income": 600, "savings_interest_income": 600}
    for region in ("NORTH_WEST", "WALES", "SCOTLAND"):
        show("r1 " + region, [([one], region)], 2027, supplied={T: [50]})
        show("r1 res " + region, [([one], region)], 2027, supplied={"pension_credit_income_tax_without_earnings": [300]})
        show("r1 none " + region, [([one], region)], 2027)
    cps = [([{"age": 70, "private_pension_income": 30_000}, {"age": 70, "savings_interest_income": 600}], "NORTH_WEST")]
    for n, r in (("full", FULL_TRANSFER_ALL), ("expanded", EXPANDED), ("neutral", NEUTRAL)):
        show("cps " + n, cps, 2026, reform=changes(r))
    show("ma", [([{"age": 70, "private_pension_income": 12_000, "savings_interest_income": 6_000}, {"age": 70, "private_pension_income": 14_070}], "SOUTH_EAST")], 2026)
    for p in (13_450, 13_451):
        show(f"cliff {p}", [([{"age": 72, "private_pension_income": 12_000, "savings_interest_income": 5_500}, {"age": 72, "private_pension_income": p}], "SOUTH_EAST")], 2026)
    show("trade", [([{"age": 70, "private_pension_income": 14_000, "self_employment_income": 5_000, "savings_interest_income": 3_000, "employment_income": 2_000}], "SOUTH_EAST")], 2026)
    show("trade T=0", [([{"age": 70, "private_pension_income": 14_000, "self_employment_income": 5_000, "savings_interest_income": 3_000, "employment_income": 2_000}], "SOUTH_EAST")], 2026, supplied={T: [0]})
    raise AssertionError("PROBE " + "\nPROBE ".join(lines))


@pytest.mark.parametrize("which", ["law", "full", "expanded", "neutral"])
def test_never_above_the_tax_and_rows_stay_apart(which):
    reform = {"law": None, "full": changes(FULL_TRANSFER_ALL), "expanded": changes(EXPANDED), "neutral": changes({**NEUTRAL, "marriage_neutral_it.max_child_age": 0})}[which]
    year = 2027 if which == "law" else 2026
    rng = np.random.default_rng(7)

    def person():
        p = {"age": int(rng.integers(68, 90)), "state_pension": float(rng.choice([0, 9_000, 12_000, 13_036]))}
        p["private_pension_income"] = float(rng.choice([0, 1_000, 5_000, 30_000, 99_000]))
        p["savings_interest_income"] = float(rng.choice([0, 1, 600, 6_000, 18_570, 40_000]))
        if rng.random() < 0.3:
            p["employment_income"] = float(rng.choice([600, 8_000, 40_000]))
        if rng.random() < 0.3:
            r = float(rng.choice([900, 5_000]))
            p.update(property_income=r, property_rental_income=r, property_finance_costs=float(rng.choice([0, r])))
        if rng.random() < 0.2:
            p["dividend_income"] = 3_000.0
        return p

    cases = [([person() for _ in range(int(rng.integers(1, 3)))], str(rng.choice(["NORTH_WEST", "WALES", "SCOTLAND"]))) for _ in range(150)]
    sim = sim_of(cases, year, reform)
    tax = np.asarray(sim.map_result(sim.calculate(T, year), "person", "benunit"), dtype=float)
    ni = np.asarray(sim.map_result(sim.calculate("ni_class_1_employee", year), "person", "benunit"), dtype=float)
    ded = np.asarray(sim.calculate(D, year), dtype=float)
    over = np.flatnonzero((ded > tax + ni + 0.03) | (ded < -0.001))
    # Taking the uncounted income off the household can never raise the tax on the rest
    # above the tax it now pays, and nobody without uncounted income is changed.
    none = [i for i, (ps, _) in enumerate(cases) if not any(p.get(k) for p in ps for k in ("savings_interest_income", "property_income", "dividend_income"))]
    off = [i for i in none if abs(ded[i] - tax[i] - ni[i]) > 0.03]
    alone = []
    for i in range(0, 150, 10):
        s1 = sim_of([cases[i]], year, reform)
        if abs(float(s1.calculate(D, year)[0]) - ded[i]) > 0.03:
            alone.append((i, float(s1.calculate(D, year)[0]), ded[i], cases[i]))
    assert not len(over) and not off and not alone, f"PROBE {which} over={[(cases[i], tax[i], ded[i]) for i in over[:3]]} off={[(cases[i], tax[i], ded[i]) for i in off[:3]]} alone={alone[:3]}"
    assert len(none) > 3

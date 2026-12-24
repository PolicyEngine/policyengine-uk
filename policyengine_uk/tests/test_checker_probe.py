"""Throwaway household checks."""

import numpy as np
import pytest

from policyengine_uk import Simulation

D = "council_tax_reduction_tax_deduction"
I = "council_tax_reduction_applicable_income"
E = "council_tax_reduction_working_age_earnings_disregard"
A = "council_tax_reduction"
R = "employment_income_tax_paid"
COUNCILS = ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER"]


def sim_of(cases, year):
    s = dict(people={}, benunits={}, households={})
    for i, (people, council) in enumerate(cases):
        names = [f"p{i}_{k}" for k in range(len(people))]
        for n, p in zip(names, people):
            s["people"][n] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{i}"] = {"members": names, "would_claim_uc": {year: False}, "is_married": {year: len(people) == 2}}
        s["households"][f"h{i}"] = {"members": names, "region": {year: "LONDON"}, "local_authority": {year: council}, "council_tax": {year: 2_146.76}}
    return Simulation(situation=s)


def out(sim, year):
    return {v: np.asarray(sim.calculate(v, year), dtype=float) for v in (D, I, E, A)}


BASE = {"age": 40, "weekly_hours": 25, "employment_income": 17_570}


def test_figures():
    year = 2026
    trust = {"miscellaneous_income": 2_000, "part_2_capital_income": 2_000, "part_2_capital_value": 9_000}
    kinds = {
        "plain": [{**BASE, R: 800}],
        "trust": [{**BASE, R: 800, **trust}],
        "trust_noreport": [{**BASE, **trust}],
        "scs": [{**BASE, R: 800, "carer_support_payment": 1_123.85, "scottish_carer_supplement": 152.10}],
        "scs0": [{**BASE, R: 800, "carer_support_payment": 1_123.85}],
        "rent": [{**BASE, R: 800, "property_income": 5_000, "property_rental_income": 5_000}],
        "pension": [{**BASE, R: 1_000, "private_pension_income": 2_000}],
        "trade_trust": [{**BASE, R: 800, "self_employment_income": 5_000, **trust}],
        "trade": [{**BASE, R: 800, "self_employment_income": 5_000}],
        "couple_trust": [{**BASE, R: 800, **trust}, {"age": 40, "employment_income": 14_570, "weekly_hours": 21}],
        "couple": [{**BASE, R: 800}, {"age": 40, "employment_income": 14_570, "weekly_hours": 21}],
        "merton_body": [{"age": 40, "weekly_hours": 21, "employment_income": 14_570, R: 900}, {"age": 42}],
        "merton_body0": [{"age": 40, "weekly_hours": 21, "employment_income": 14_570}, {"age": 42}],
    }
    cases = [(p, c) for p in kinds.values() for c in COUNCILS]
    joint = out(sim_of(cases, year), year)
    lines = []
    for k, name in enumerate(kinds):
        lines.append(f"{name}: " + " | ".join(f"{joint[D][4 * k + j]:.2f} {joint[I][4 * k + j]:.2f} {joint[E][4 * k + j]:.2f} {joint[A][4 * k + j]:.2f}" for j in range(4)))
    raise AssertionError("PROBE " + "\nPROBE ".join(lines))


@pytest.mark.parametrize("year", [2023, 2025, 2027])
def test_income_left_out_changes_nothing(year):
    rng = np.random.default_rng(year)
    plain, extra, info = [], [], []
    for i in range(160):
        pay = float(rng.choice([260, 5_000, 12_570, 17_570, 26_561, 50_270, 60_000]))
        p = {**BASE, "employment_income": pay, R: float(rng.choice([0, 1, 500, pay * 0.2, pay * 0.4])), "private_pension_income": float(rng.choice([0, 1, 2_000, 12_570, 40_000]))}
        if rng.random() < 0.3:
            p["self_employment_income"] = float(rng.choice([500, 5_000, 20_000]))
        if rng.random() < 0.4:
            odd = float(rng.choice([1, 999, 1_001, 3_000]))
            p.update(miscellaneous_income=odd, income_not_otherwise_charged=odd)
        q = dict(p)
        amount = float(rng.choice([1, 999, 1_001, 2_000, 12_345, 60_000]))
        kind = i % 4
        if kind == 0:
            q["dividend_income"] = amount
        elif kind == 1:
            q["savings_interest_income"] = amount
        elif kind == 2:
            q.update(property_income=amount, property_rental_income=amount)
        else:
            q["miscellaneous_income"] = p.get("miscellaneous_income", 0) + amount
            q.update(part_2_capital_income=amount, part_2_capital_income_source="MISCELLANEOUS_INCOME")
        c = COUNCILS[int(rng.integers(0, 4))]
        live = {"NEWHAM": 2023, "WESTMINSTER": 2013}.get(c, 2025)
        if year < live:
            c = "WESTMINSTER"
        plain.append(([p], c))
        extra.append(([q], c))
        info.append((kind, amount, c, p))
    a, b = out(sim_of(plain, year), year), out(sim_of(extra, year), year)
    bad = [(k, round(a[D][i], 2), round(b[D][i], 2)) for i, k in enumerate(info) if abs(a[D][i] - b[D][i]) > 0.05]
    assert not bad, f"PROBE {len(bad)} of 160 " + "\n".join(map(str, bad[:8]))

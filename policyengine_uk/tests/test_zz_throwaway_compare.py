import hashlib

import numpy as np

from policyengine_uk import Simulation

VARIABLES = """income_tax taxable_dividend_income adjusted_net_income personal_allowance
dividend_income_tax income_tax_reductions marriage_allowance_tax_reduction CB_HITC
child_benefit tax_band is_higher_earner received_allowances_dividend_income
received_allowances_savings_income legacy_means_test_income_tax
meets_marriage_allowance_income_conditions makes_marriage_allowance_election""".split()


def simulation(n, year, rng, scenario=None):
    people, benunits, households = {}, {}, {}
    steps = [42_385, 50_000, 50_270, 60_000, 80_000, 100_000, 125_140, 150_000]
    for i in range(n):
        same = rng.random() < 0.3
        first = None
        for k in range(2):
            target = float(rng.choice(steps)) + int(rng.integers(0, 40)) * 50
            d = round(float(rng.random() * target * 0.6), 2)
            s = round(float(rng.random() * 4000), 2) if rng.random() < 0.5 else 0
            pay = round(target - d - s + int(rng.integers(-2, 3)) / 100, 2)
            if rng.random() < 0.2:
                pay += rng.random()
            p = dict(age=int(rng.integers(25, 60)), employment_income=max(pay, 0), dividend_income=d, savings_interest_income=s)
            if rng.random() < 0.3:
                p["gift_aid"] = round(float(rng.random() * 900), 2)
            if rng.random() < 0.3:
                p["employee_pension_contributions"] = round(float(rng.random() * 9000), 2)
            if same and first:
                p = dict(first, age=p["age"])
            first = p
            if rng.random() < 0.3:
                p = dict(age=p["age"], employment_income=float(rng.integers(0, 12000)))
            people[f"p{i}{k}"] = {key: {year: v} for key, v in p.items()}
        people[f"c{i}"] = {"age": {year: 5}}
        m = [f"p{i}0", f"p{i}1", f"c{i}"]
        benunits[f"b{i}"] = {"members": m, "is_married": {year: True}, "child_benefit_opts_out": {year: bool(rng.random() < 0.3)}, "would_claim_child_benefit": {year: True}}
        households[f"h{i}"] = {"members": m, "country": {year: ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][i % 4]}}
    return Simulation(situation=dict(people=people, benunits=benunits, households=households), scenario=scenario)


def test_print():
    out = []
    for year in (2016, 2017, 2018, 2020, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2030):
        sim = simulation(400, year, np.random.default_rng(year))
        for name in VARIABLES:
            values = np.asarray(sim.calculate(name, year))
            if name == "tax_band":
                values = values.astype("U12")
            out.append(f"{year} {name} {values.dtype} {hashlib.sha256(values.tobytes()).hexdigest()[:12]}")
    y = 2015
    rows = [(20_000, 30_000), (60_000, 10_000), (42_385, 23_000), (95_000, 23_000), (12_000.20, 27_346.32)]
    names = [f"q{i}" for i in range(len(rows))]
    sim = Simulation(situation={
        "people": {q: {"age": {y: 40}, "employment_income": {y: a}, "dividend_income": {y: b}} for q, (a, b) in zip(names, rows)},
        "benunits": {"b" + q: {"members": [q]} for q in names},
        "households": {"h" + q: {"members": [q], "country": {y: "ENGLAND"}} for q in names},
    })
    for name in ("income_tax", "dividend_income_tax", "earned_income_tax"):
        out.append(f"2015 {name} {sim.calculate(name, y).tolist()}")
    assert False, "\n" + "\n".join("ROW " + o for o in out)

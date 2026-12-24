"""A throwaway look at many households. Each test fails with its figures."""

import random

import numpy as np
import pytest

from policyengine_uk import Simulation

E = "high_value_council_tax_surcharge_deferral_eligible"
KINDS = {
    "self_employment_income": 1_500_000,
    "capital_allowances": 300_000,
    "loss_relief": 300_000,
    "property_income": 700_000,
    "miscellaneous_income": 400_000,
    "private_pension_income": 900_000,
    "savings_interest_income": 90_000,
    "dividend_income": 200_000,
    "statutory_maternity_pay": 200_000,
    "employee_pension_contributions": 400_000,
    "employment_expenses": 90_000,
    "carers_allowance": 300_000,
    "state_pension": 1_000_000,
    "rent_from_boarders_and_lodgers": 900_000,
    "deficiency_relief": 9_000,
}


def build(homes, year):
    people, benunits, households = {}, {}, {}
    for i, adults in enumerate(homes):
        ms = []
        for j, (age, a) in enumerate(adults):
            ms.append(f"p{i}_{j}")
            people[ms[-1]] = {"age": {year: age}, **{k: {year: v / 100} for k, v in a.items()}}
            benunits[f"b{i}_{j}"] = {"members": [ms[-1]]}
        households[f"h{i}"] = {
            "members": ms,
            "region": {year: "LONDON"},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "main_residence_value": {year: 4_000_000},
            "savings": {year: 100_000},
        }
    return Simulation(situation={"people": people, "benunits": benunits, "households": households})


@pytest.mark.parametrize("year", [2028, 2030, 2033])
def test_random_incomes(year):
    rng = random.Random(year)
    homes = []
    for i in range(600):
        adults = []
        for j in range(rng.randint(1, 4)):
            a = {k: rng.randint(0, m) for k, m in KINDS.items() if rng.random() < 0.35}
            a["employment_income"] = 3_000_000 if j == 0 else rng.randint(0, 100_000)
            adults.append((rng.choice([30, 50, 67, 76]), a))
        homes.append(adults)
    first = build(homes, year)
    who = np.repeat(np.arange(600), [len(h) for h in homes])
    pence = np.rint(first.calculate("total_income", year).astype(float) * 100)
    totals = np.bincount(who, pence)
    within = np.arange(600) % 2 == 0
    kept = []
    for i, h in enumerate(homes):
        pay = 3_000_000 + int(3_500_000 + (0 if within[i] else 1) - totals[i])
        kept.append(pay > 600_000)
        h[0][1]["employment_income"] = max(pay, 0)
    kept = np.array(kept)
    sim = build(homes, year)
    wrong = np.flatnonzero((sim.calculate(E, year) != within) & kept)
    stored = np.bincount(who, sim.calculate("total_income", year).astype(float))
    raise AssertionError(
        f"{year}: kept {kept.sum()}, wrong {len(wrong)}; stored says wrong "
        f"{int(((stored <= 35_000) != within)[kept].sum())}; "
        + str([(int(i), bool(within[i]), float(stored[i]), homes[i]) for i in wrong[:2]])
    )


def test_reform_of_a_part():
    rows = []
    for reform in [
        {"gov.hmrc.income_tax.allowances.trading_allowance": 0},
        {"gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income": True},
    ]:
        try:
            s = {
                "people": {"a": {"age": {2028: 50}, "employment_income": {2028: 34_000.10}, "self_employment_income": {2028: 999.90}}},
                "benunits": {"b": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "region": {2028: "LONDON"}, "tenure_type": {2028: "OWNED_OUTRIGHT"}, "main_residence_value": {2028: 4_000_000}, "savings": {2028: 100_000}}},
            }
            sim = Simulation(situation=s, reform=reform)
            rows.append((float(sim.calculate("total_income", 2028)[0]), bool(sim.calculate(E, 2028)[0])))
        except Exception as e:
            rows.append(repr(e)[:80])
    raise AssertionError(str(rows))


def test_capital_mix():
    def home(**h):
        return h

    cases = [
        ("land 10% off, exactly", {"owned_land": 10_000, "savings": 7_000}, {}),
        ("land, a penny over", {"owned_land": 10_000, "savings": 7_000.01}, {}),
        ("two lisas", {"savings": 1_000}, {"lifetime_isa_balance": 20_000}),
        ("lisa at 60", {"savings": 6_000}, {"lifetime_isa_balance": 10_000, "age": 60}),
        ("lisa at 60 over", {"savings": 6_000.01}, {"lifetime_isa_balance": 10_000, "age": 60}),
        ("negative savings", {"savings": -5_000, "cash_isa": 16_000.01}, {}),
        ("large land and debt", {"owned_land": 200_000, "owned_land_secured_debt": 164_000}, {}),
        ("large land and debt over", {"owned_land": 200_000, "owned_land_secured_debt": 163_999.99}, {}),
    ]
    people, benunits, households = {}, {}, {}
    for i, (_, h, p) in enumerate(cases):
        people[f"p{i}"] = {"age": {2028: p.get("age", 50)}, "employment_income": {2028: 60_000}, **{k: {2028: v} for k, v in p.items() if k != "age"}}
        benunits[f"b{i}"] = {"members": [f"p{i}"]}
        households[f"h{i}"] = {"members": [f"p{i}"], "region": {2028: "LONDON"}, "tenure_type": {2028: "OWNED_OUTRIGHT"}, "main_residence_value": {2028: 4_000_000}, **{k: {2028: v} for k, v in h.items()}}
    sim = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    raise AssertionError(str(list(zip([c[0] for c in cases], sim.calculate(E, 2028).tolist()))))


def test_carried_forward():
    """Amounts entered for 2026 grow to 2028."""
    s = {
        "people": {"a": {"age": {2026: 50}, "employment_income": {2026: 20_000.33}, "private_pension_income": {2026: 1_000.77}}},
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "region": {2026: "LONDON"}, "tenure_type": {2026: "OWNED_OUTRIGHT"}, "main_residence_value": {2026: 4_000_000}, "savings": {2026: 100_000}}},
    }
    sim = Simulation(situation=s)
    rows = []
    for y in (2028, 2029, 2035):
        rows.append((y, float(sim.calculate("total_income", y)[0]), bool(sim.calculate(E, y)[0]), float(sim.calculate("high_value_council_tax_surcharge_deferred", y)[0])))
    raise AssertionError(str(rows))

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


def draw(rng, lead):
    """One adult's amounts in pence. Each allowance or limit takes whole pounds."""
    a = {}

    def maybe(name, low, high, step=1, chance=0.4):
        if rng.random() < chance:
            a[name] = rng.randint(low // step, high // step) * step

    maybe("self_employment_income", 500_000, 1_200_000)
    if "self_employment_income" in a:
        maybe("loss_relief", 0, 100_000, 100)
        maybe("capital_allowances", 0, 100_000, 100)
    maybe("property_income", 110_000, 500_000)
    maybe("miscellaneous_income", 110_000, 300_000)
    maybe("private_pension_income", 0, 600_000)
    maybe("savings_interest_income", 0, 90_000)
    maybe("dividend_income", 20_000, 200_000)
    if "dividend_income" in a:
        maybe("deficiency_relief", 0, 9_000)
    maybe("statutory_maternity_pay", 0, 200_000)
    maybe("rent_from_boarders_and_lodgers", 760_000, 900_000, chance=0.2)
    maybe("employment_expenses", 0, 90_000)
    maybe("employee_pension_contributions", 0, 300_000)
    a["employment_income"] = 3_000_000 if lead else rng.randint(600_000, 700_000)
    return a


OFF = {"loss_relief", "capital_allowances"}
MINUS = {"deficiency_relief", "employment_expenses", "employee_pension_contributions"}


def odd_pence(age, a):
    """The total's pence beyond whole pounds, worked in whole pence."""
    t = 0
    for k, v in a.items():
        if k in OFF or (k == "employee_pension_contributions" and age >= 75):
            continue
        t += -v if k in MINUS else v
    return t % 100


@pytest.mark.parametrize("seed", range(6))
def test_random_incomes(seed):
    year, n = 2028, 700
    rng = random.Random(seed)
    homes = [
        [(rng.choice([30, 50, 67, 76]), draw(rng, j == 0)) for j in range(rng.randint(1, 3))]
        for _ in range(n)
    ]
    stored = np.asarray(build(homes, year).calculate("total_income", year), dtype=float)
    totals, k, bad = [], 0, 0
    for h in homes:
        t = 0
        for age, a in h:
            odd = odd_pence(age, a)
            pence = round((stored[k] * 100 - odd) / 100) * 100 + odd
            bad += abs(pence - stored[k] * 100) > 3
            t += pence
            k += 1
        totals.append(t)
    kept, within = [], []
    for i, h in enumerate(homes):
        within.append(i % 2 == 0)
        pay = 3_000_000 + 3_500_000 + i % 2 - totals[i]
        kept.append(pay > 600_000)
        h[0][1]["employment_income"] = max(pay, 0)
    kept, within = np.array(kept), np.array(within)
    sim = build(homes, year)
    who = np.repeat(np.arange(n), [len(h) for h in homes])
    after = np.bincount(who, np.asarray(sim.calculate("total_income", year), dtype=float))
    wrong = np.flatnonzero((sim.calculate(E, year) != within) & kept)
    raise AssertionError(
        f"seed {seed}: kept {kept.sum()}, off {bad}, wrong {len(wrong)}, stored wrong "
        f"{int((np.rint(after * 100) > 3_500_000)[kept & within].sum() + (np.rint(after * 100) <= 3_500_000)[kept & ~within].sum())} "
        + str([(bool(within[i]), float(after[i]), homes[i]) for i in wrong[:1]])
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

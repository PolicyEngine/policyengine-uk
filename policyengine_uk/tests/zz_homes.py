"""Throwaway: made-up homes; every variable of one tree's model, saved to a file.

python zz_homes.py YEAR on|off OUT"""

import sys

import numpy as np

SWITCH = "gov.hmrc.pensions.low_earners_pension_payment.in_effect"
REGIONS = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def money(g, a, b):
    return float(np.round(g.uniform(a, b), 2))


def adult(g, age, saver):
    works = age < 66 or g.random() < 0.35
    wage = money(g, *[(2_000, 12_570), (12_570, 17_000), (17_000, 45_000), (45_000, 70_000), (95_000, 140_000)][g.choice(5, p=[0.35, 0.25, 0.2, 0.13, 0.07])])
    a = {"age": age, "employment_income": wage if works else 0.0, "hours_worked": 52.0 * int(g.integers(8, 41)) if works else 0.0}
    if works and saver:
        share = g.choice([0.05, 0.08, 0.3, 0.9], p=[0.35, 0.35, 0.2, 0.1])
        a["employee_pension_contributions"] = float(np.round(wage * share, 2))
    for name, chance, low, high in (
        ("personal_pension_contributions", 0.15, 100, 5_000),
        ("savings_interest_income", 0.3, 5, 7_000),
        ("dividend_income", 0.15, 50, 9_000),
        ("property_income", 0.12, 500, 14_000),
        ("self_employment_income", 0.12, 1_100, 20_000),
        ("gift_aid", 0.1, 10, 900),
        ("other_tax_credits", 0.05, 20, 900),
        ("childcare_expenses", 0.0, 0, 1),
    ):
        if g.random() < chance:
            a[name] = money(g, low, high)
    if "property_income" in a and g.random() < 0.5:
        a["property_finance_costs"] = money(g, 100, 6_000)
    if age >= 66:
        a["state_pension"] = money(g, 4_000, 12_500)
        if g.random() < 0.5:
            a["private_pension_income"] = money(g, 300, 9_000)
    return a


def situation(year, count):
    g = np.random.default_rng([20261227, year])
    people, units, homes = {}, {}, {}
    for h in range(count):
        kind = h % 6  # single, couple, couple and children, lone parent, pensioners, two families
        age = int(g.integers(67, 85)) if kind == 4 else int(g.integers(20, 64))
        family = [adult(g, age, True)]
        if kind in (1, 2, 5) or (kind == 4 and g.random() < 0.6):
            family.append(adult(g, max(18, age - int(g.integers(0, 5))), g.random() < 0.4))
        couple = len(family) == 2
        if kind in (2, 3):
            family += [{"age": int(g.integers(0, 16))} for _ in range(int(g.integers(1, 4)))]
        families = [(family, couple)]
        if kind == 5:
            families.append(([adult(g, 23, True)], False))
        everyone = []
        for k, (members, pair) in enumerate(families):
            names = [f"p{h}_{k}_{i}" for i in range(len(members))]
            people.update(zip(names, members))
            units[f"b{h}_{k}"] = {
                "members": names,
                "is_married": {year: bool(pair)},
                # Universal Credit, or the older means tests it replaces.
                "would_claim_uc": {year: bool(g.random() < 0.5)},
                "would_claim_pc": {year: True},
            }
            everyone += names
        homes[f"h{h}"] = {
            "members": everyone,
            "region": {year: REGIONS[int(g.integers(0, 5))]},
            "rent": {year: money(g, 3_000, 12_000) if g.random() < 0.55 else 0.0},
            "council_tax": {year: money(g, 900, 2_600)},
            "tenure_type": {year: "RENT_FROM_COUNCIL"} if g.random() < 0.55 else {year: "OWNED_OUTRIGHT"},
        }
    used = sorted({k for p in people.values() for k in p})
    people = {n: {k: {year: p.get(k, 0)} for k in used} for n, p in people.items()}
    return {"people": people, "benunits": units, "households": homes}


def main(year, state, out):
    import policyengine_uk
    from policyengine_uk import Simulation

    reform = {SWITCH: {"2010-01-01.2040-12-31": False}} if state == "off" else None
    sim = Simulation(situation=situation(year, 50), **({"reform": reform} if reform else {}))
    arrays, failed = {}, []
    # The results first, in one order; then every other variable.
    first = ["household_net_income", "hbai_household_net_income", "gov_balance"]
    for name in first + sorted(set(sim.tax_benefit_system.variables) - set(first)):
        try:
            value = np.asarray(sim.calculate(name, year))
            arrays[name] = value.astype(str) if value.dtype == object else value
        except Exception as error:
            failed.append(f"{name}: {type(error).__name__}")
    np.savez(out, **arrays, zz_failed=np.array(failed, dtype=str), zz_file=np.array(policyengine_uk.__file__))


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3])

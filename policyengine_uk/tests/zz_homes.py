"""Throwaway: made-up homes; every variable of one tree's model, saved to a file.

python zz_homes.py YEAR STATE OUT"""

import sys

import numpy as np

REGIONS = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]


def adult(g, age):
    p = {"age": age}
    pay = float(np.round(g.choice([g.uniform(500, 12_570), g.uniform(12_570, 16_000), g.uniform(16_000, 60_000), g.uniform(60_000, 150_000)], p=[0.35, 0.3, 0.25, 0.1]), 2))
    if age < 66 and g.random() < 0.85:
        p.update(employment_income=pay, hours_worked=float(52 * int(g.integers(5, 45))))
        if g.random() < 0.75:
            p["employee_pension_contributions"] = float(np.round(pay * g.choice([0.03, 0.08, 0.5, 1.0], p=[0.4, 0.4, 0.15, 0.05]), 2))
        if g.random() < 0.2:
            p["employer_pension_contributions"] = float(np.round(pay * 0.05, 2))
    for name, chance, top in (
        ("personal_pension_contributions", 0.15, 9_000), ("savings_interest_income", 0.35, 6_000), ("dividend_income", 0.2, 7_000),
        ("self_employment_income", 0.15, 25_000), ("property_income", 0.1, 12_000), ("gift_aid", 0.12, 600), ("payroll_giving", 0.05, 300),
        ("other_tax_credits", 0.06, 900), ("private_pension_income", 0.1 if age < 66 else 0.6, 12_000), ("capital_gains", 0.05, 20_000), ("statutory_maternity_pay", 0.04, 5_000),
        ("pip_dl_reported", 0.08, 4_000), ("student_loan_repayments", 0.04, 700), ("savings", 0.3, 20_000),
    ):
        if g.random() < chance:
            p[name] = float(np.round(g.uniform(5, top), 2))
    if "self_employment_income" in p and g.random() < 0.3:
        p["self_employment_income"] *= -0.3
    if age >= 66:
        p["state_pension"] = float(np.round(g.uniform(3_000, 12_500), 2))
    if g.random() < 0.05:
        p["is_blind"] = True
    if g.random() < 0.05:
        p["care_hours"] = 40.0
    return p


def situation(year, count, names):
    g = np.random.default_rng([90210, year])
    people, units, homes = {}, {}, {}
    for h in range(count):
        members = []
        for k in range(1 + int(g.random() < 0.25)):  # families in the home
            age = int(g.integers(66, 88)) if g.random() < 0.2 else int(g.integers(18, 66))
            pair = bool(g.random() < 0.6)
            family = [adult(g, age)] + ([adult(g, max(18, age + int(g.integers(-6, 7))))] if pair else [])
            if age < 55:
                family += [{"age": int(g.integers(0, 18))} for _ in range(int(g.choice([0, 1, 2, 4], p=[0.4, 0.3, 0.2, 0.1])))]
            ids = [f"p{h}_{k}_{i}" for i in range(len(family))]
            people.update(zip(ids, family))
            units[f"b{h}_{k}"] = {"members": ids, "is_married": {year: pair and bool(g.random() < 0.8)}, "would_claim_uc": {year: bool(g.random() < 0.6)}}
            members += ids
        homes[f"h{h}"] = {
            "members": members,
            "region": {year: REGIONS[int(g.integers(0, 5))]},
            "rent": {year: float(np.round(g.uniform(2_000, 14_000), 2)) if g.random() < 0.6 else 0.0},
            "council_tax": {year: float(np.round(g.uniform(700, 3_000), 2))},
            "tenure_type": {year: str(g.choice(["RENT_PRIVATELY", "RENT_FROM_HA", "OWNED_WITH_MORTGAGE"]))},
        }
    used = sorted({k for p in people.values() for k in p if k in names})
    return {"people": {n: {k: {year: p.get(k, 0)} for k in used} for n, p in people.items()}, "benunits": units, "households": homes}


def main(year, state, out):
    import policyengine_uk
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    names = {k for k, v in CountryTaxBenefitSystem().variables.items() if v.entity.key == "person"}
    sim = Simulation(situation=situation(year, 50, names))
    arrays, failed = {}, []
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

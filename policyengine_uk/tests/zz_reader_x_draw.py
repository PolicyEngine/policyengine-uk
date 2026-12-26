"""Throwaway: draw made-up homes and save the results. Not for merging."""

import sys

import numpy as np

NATIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
PERSON = ["employment_income", "self_employment_income", "property_income", "property_finance_costs", "savings_interest_income", "dividend_income", "private_pension_income", "gift_aid", "capital_gains", "personal_pension_contributions", "employee_pension_contributions", "other_tax_credits"]
OUT_P = ["income_tax", "capital_gains_tax", "national_insurance", "makes_marriage_allowance_election", "uses_property_allowance", "income_tax_before_winter_fuel_payment_charge", "income_tax_pre_charges", "income_tax_reductions", "winter_fuel_payment_charge"]
OUT_H = ["household_net_income", "hbai_household_net_income", "household_tax", "household_benefits", "gov_tax"]
OUT_B = ["universal_credit", "housing_benefit", "pension_credit", "child_benefit"]


def person(rng, age, kind):
    d = dict.fromkeys(PERSON, 0.0)
    d["age"] = age
    if age < 16:
        return d
    c = rng.random
    if c() < 0.65:
        d["employment_income"] = float(rng.choice([rng.uniform(0, 20000), rng.uniform(10000, 60000), rng.uniform(40000, 180000), 12570, 12571, 50270, 100000, 125140], p=[0.4, 0.3, 0.15, 0.03, 0.03, 0.03, 0.03, 0.03]))
    if c() < 0.2:
        d["self_employment_income"] = float(rng.uniform(-8000, 40000))
    if c() < 0.2:
        d["property_income"] = float(rng.choice([rng.uniform(0, 1500), rng.uniform(0, 20000)]))
        if c() < 0.5:
            d["property_finance_costs"] = float(rng.uniform(0, 6000))
    if c() < 0.25:
        d["savings_interest_income"] = float(rng.choice([rng.uniform(0, 1200), rng.uniform(0, 20000)]))
    if c() < 0.25:
        d["dividend_income"] = float(rng.choice([rng.uniform(0, 6000), rng.uniform(0, 60000)]))
    if age >= 66:
        d["private_pension_income"] = float(rng.uniform(0, 25000)) if c() < 0.8 else 0.0
    if c() < 0.6:
        d["gift_aid"] = float(rng.choice([rng.uniform(0, 50), rng.uniform(0, 1500), rng.uniform(0, 12000), -100], p=[0.3, 0.4, 0.28, 0.02]))
    if c() < 0.15:
        d["capital_gains"] = float(rng.uniform(-3000, 40000))
    if c() < 0.15:
        d["personal_pension_contributions"] = float(rng.uniform(0, 6000))
    if c() < 0.15:
        d["employee_pension_contributions"] = float(rng.uniform(0, 4000))
    if c() < 0.05:
        d["other_tax_credits"] = float(rng.uniform(0, 2000))
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in d.items()}


def draw(rng, n):
    homes = []
    kinds = ["single", "married", "unmarried", "family", "lone", "two families", "pensioners", "pensioner"]
    for i in range(n):
        kind = kinds[i % len(kinds)]
        a = int(rng.integers(20, 60))
        if kind == "single":
            b = [[person(rng, a, kind)]]
        elif kind in ("married", "unmarried"):
            b = [[person(rng, a, kind), person(rng, a, kind)]]
        elif kind == "family":
            b = [[person(rng, a, kind), person(rng, a, kind), person(rng, 5, kind), person(rng, 9, kind)]]
        elif kind == "lone":
            b = [[person(rng, a, kind), person(rng, 7, kind)]]
        elif kind == "two families":
            b = [[person(rng, 55, kind), person(rng, 56, kind)], [person(rng, 25, kind)]]
        elif kind == "pensioners":
            b = [[person(rng, 72, kind), person(rng, 74, kind)]]
        else:
            b = [[person(rng, 79, kind)]]
        homes.append((kind, b))
    return homes


def situation(homes, year, regions):
    P, B, H = {}, {}, {}
    for h, (kind, bens) in enumerate(homes):
        all_ = []
        for b, members in enumerate(bens):
            names = []
            for m, facts in enumerate(members):
                n = f"p{h}_{b}_{m}"
                P[n] = {k: {year: v} for k, v in facts.items()}
                names.append(n)
            B[f"b{h}_{b}"] = {"members": names, "is_married": {year: kind in ("married", "family", "pensioners", "two families") and len(members) > 1}, "would_claim_uc": {year: True}}
            all_ += names
        H[f"h{h}"] = {"members": all_, "region": {year: regions[h]}, "rent": {year: 6000.0}, "tenure_type": {year: "RENT_PRIVATELY"}}
    return dict(people=P, benunits=B, households=H)


def everyone(year, n):
    homes, regions = [], []
    for r, region in enumerate(NATIONS):
        homes += draw(np.random.default_rng([year, r, 77]), n)
        regions += [region] * n
    return homes, regions


def main(out, years, n, extra):
    import policyengine_uk
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    print(policyengine_uk.__file__)
    res = {}
    for year in years:
        homes, regions = everyone(year, n)
        for reform in ([None, {"gov.hmrc.income_tax.rates.uk[0].rate": {f"{year}-01-01.{year + 1}-12-31": 0.25}}] if year == 2026 else [None]):
            sim = Simulation(situation=situation(homes, year, regions), reform=reform)
            key = f"{year}|{'reform' if reform else ''}"
            for v in OUT_P + OUT_B + OUT_H + extra:
                if v in sim.tax_benefit_system.variables:
                    res[f"{key}|{v}"] = np.asarray(sim.calculate(v, year), dtype=float)
    np.savez(out, **res)


if __name__ == "__main__":
    main(sys.argv[1], [int(y) for y in sys.argv[2].split(",")], int(sys.argv[3]), ["gift_aid_charge", "taxable_dividend_income", "received_allowances_dividend_income"])

"""Throwaway: draw made-up homes and save the results. Not for merging."""

import sys

import numpy as np

NATIONS = ["SCOTLAND", "LONDON", "WALES", "NORTHERN_IRELAND"]
OUT = {
    "p": ["income_tax", "carers_allowance", "carer_support_payment", "is_entitled_to_carer_benefit", "young_carer_grant"],
    "b": ["universal_credit", "housing_benefit", "pension_credit", "child_benefit", "income_support", "partners_care_for_same_severely_disabled_person", "uc_assessable_capital"],
    "h": ["household_net_income", "hbai_household_net_income", "household_tax", "household_benefits", "hbai_benefits", "gov_spending", "gov_balance", "council_tax_benefit"],
}


def person(rng, age):
    c = rng.random
    d = {"age": age, "care_hours": 0.0, "cares_for_severely_disabled_person": True, "would_claim_carers_allowance": bool(c() < 0.7), "employment_income": 0.0, "self_employment_income": 0.0, "maternity_allowance": 0.0, "savings_interest_income": 0.0, "state_pension": 0.0}
    if age >= 14 and c() < 0.7:
        d["care_hours"] = float(rng.choice([15.99, 16, 20, 34.9, 35, 50, -3, 0]))
        d["cares_for_severely_disabled_person"] = bool(c() < 0.85)
    if age >= 16 and c() < 0.5:
        d["employment_income"] = round(float(rng.choice([rng.uniform(0, 9000), rng.uniform(9000, 60000)])), 2)
    if age >= 18 and c() < 0.1:
        d["self_employment_income"] = round(float(rng.uniform(-9000, 20000)), 2)
    if 16 <= age < 50 and c() < 0.08:
        d["maternity_allowance"] = 9000.0
    if age >= 66:
        d["state_pension"] = 9500.0
    return d


def draw(rng, n):
    kinds = ["alone", "parent and child", "two siblings", "young couple", "two families", "grandparent", "ordinary family"]
    homes = []
    y = lambda: int(rng.choice([15, 16, 17, 18, 19, 20]))
    for i in range(n):
        k = kinds[i % len(kinds)]
        if k == "alone":
            b = [[person(rng, y())]]
        elif k == "parent and child":
            b = [[person(rng, 45), person(rng, y())]]
        elif k == "two siblings":
            b = [[person(rng, 47), person(rng, 44), person(rng, y()), person(rng, y())]]
        elif k == "young couple":
            b = [[person(rng, int(rng.integers(16, 21))), person(rng, int(rng.integers(16, 21)))]]
        elif k == "two families":
            b = [[person(rng, 50), person(rng, y())], [person(rng, int(rng.integers(18, 21)))]]
        elif k == "grandparent":
            b = [[person(rng, 78)], [person(rng, y())]]
        else:
            b = [[person(rng, 40), person(rng, 38), person(rng, 5), person(rng, 12)]]
        homes.append((k, b))
    return homes


def situation(homes, year, region):
    P, B, H = {}, {}, {}
    for h, (kind, bens) in enumerate(homes):
        all_ = []
        for b, members in enumerate(bens):
            names = []
            for m, facts in enumerate(members):
                n = f"p{h}_{b}_{m}"
                P[n] = {k: {year: v} for k, v in facts.items()}
                names.append(n)
            B[f"b{h}_{b}"] = {"members": names, "would_claim_uc": {year: True}}
            all_ += names
        H[f"h{h}"] = {"members": all_, "region": {year: region[h]}, "rent": {year: 6000.0}, "tenure_type": {year: "RENT_PRIVATELY"}}
    return dict(people=P, benunits=B, households=H)


def everyone(year, n):
    homes, regions = [], []
    for r, region in enumerate(NATIONS):
        m = n if region == "SCOTLAND" else n // 5
        homes += draw(np.random.default_rng([year, r, 34]), m)
        regions += [region] * m
    return homes, regions


def main(out, years, n):
    import policyengine_uk
    from policyengine_uk import Simulation

    print(policyengine_uk.__file__)
    res = {}
    for year in years:
        homes, regions = everyone(year, n)
        for reform in [None, "taper"] if year == 2026 else [None]:
            sim = Simulation(situation=situation(homes, year, regions), reform={"gov.dwp.universal_credit.means_test.reduction_rate": {f"{year}-01-01.{year + 1}-12-31": 0.4}} if reform else None)
            for g, names in OUT.items():
                for v in names:
                    if v in sim.tax_benefit_system.variables:
                        res[f"{year}|{reform or ''}|{v}"] = np.asarray(sim.calculate(v, year), dtype=float)
    np.savez(out, **res)


if __name__ == "__main__":
    main(sys.argv[1], [int(y) for y in sys.argv[2].split(",")], int(sys.argv[3]))

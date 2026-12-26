"""Throwaway: outputs over drawn homes, to compare two commits."""
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

OUT = """household_net_income hbai_household_net_income household_tax household_benefits gov_balance gov_spending
universal_credit pension_credit housing_benefit income_support esa_income esa_contrib jsa_income child_tax_credit
working_tax_credit child_benefit council_tax_benefit income_tax national_insurance carers_allowance winter_fuel_allowance
uc_child_element uc_individual_child_element uc_disability_elements uc_LCWRA_element child_minimum_guarantee_addition minimum_guarantee
housing_benefit_non_dep_deductions household_benefits_individual_non_dep_deduction tax_free_childcare extended_childcare_entitlement
benefit_cap_reduction has_own_esa_award esa_includes_support_component income_support_eligible scottish_child_payment winter_heating_payment
is_qualifying_young_person_for_child_benefit is_qualifying_young_person_for_pension_credit social_security_income""".split()
REG = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SOUTH_WEST"]

def draw(rng, year, n=170):
    P, B, H = {}, {}, {}
    def put(d): return {k: {year: v} for k, v in d.items()}
    for h in range(n):
        members = []
        fams = rng.choice([1, 1, 2, 2, 3])
        for f in range(fams):
            names = []
            age = rng.choice([19, 22, 24, 25, 35, 45, 55, 64, 66, 70, 80])
            for a in range(rng.choice([1, 2])):
                n_ = f"p{h}_{f}_a{a}"
                x = {"age": age + a, "employment_income": rng.choice([0, 0, 1, 6000, 9500, 12570, 20000, 45000, 105000]),
                     "weekly_hours": rng.choice([0, 15, 16, 30, 40])}
                if rng.random() < .2: x["self_employment_income"] = rng.choice([-5000, 0, 8000])
                if rng.random() < .35: x["esa_contrib_reported"] = rng.choice([1, 2000, 4786.6, 7308.6, -10])
                if rng.random() < .15: x["esa_income_reported"] = rng.choice([1000, 5000])
                if rng.random() < .2: x["is_disabled_for_benefits"] = True
                if rng.random() < .1: x["is_carer_for_benefits"] = True; x["income_support_reported"] = 100
                if rng.random() < .1: x["pip_dl_category"] = "STANDARD"
                if rng.random() < .3 and age > 54: x["private_pension_income"] = rng.choice([3000, 5460, 19000])
                if age >= 66: x["state_pension_reported"] = rng.choice([0, 6000, 11500])
                if rng.random() < .15: x["savings_interest_income"] = rng.choice([50, 2000])
                P[n_] = put(x); names.append(n_)
            if f == 0 or rng.random() < .3:
                for c in range(rng.choice([0, 0, 1, 2, 3, 4])):
                    n_ = f"p{h}_{f}_c{c}"; ca = rng.choice([0, 2, 3, 6, 8, 9, 12, 15, 16, 17, 18, 19])
                    x = {"age": ca}
                    if ca >= 16:
                        x["current_education"] = rng.choice(["UPPER_SECONDARY", "POST_SECONDARY", "TERTIARY", "NOT_IN_EDUCATION"])
                        if rng.random() < .4: x["esa_contrib_reported"] = rng.choice([100, 3000])
                        if rng.random() < .2: x["employment_income"] = 4000
                    if rng.random() < .15: x["dla_sc_category"] = rng.choice(["MIDDLE", "HIGHER"])
                    P[n_] = put(x); names.append(n_)
            u = {"would_claim_uc": rng.random() < .6, "would_claim_pc": rng.random() < .8, "would_claim_housing_benefit": rng.random() < .7,
                 "would_claim_child_benefit": True}
            if rng.random() < .15: P[names[0]]["housing_benefit_reported"] = {year: 1}
            if rng.random() < .1: P[names[0]]["child_tax_credit_reported"] = {year: 1000}
            B[f"b{h}_{f}"] = {"members": names, **put({k: v for k, v in u.items()})}
            members += names
        H[f"h{h}"] = {"members": members, **put({"region": rng.choice(REG), "rent": rng.choice([0, 5000, 12000, 24000]),
             "tenure_type": rng.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_WITH_MORTGAGE", "OWNED_OUTRIGHT"]),
             "council_tax": rng.choice([0, 1500, 2500]), "mortgage_interest_repayment": rng.choice([0, 4000]), "mortgage_debt": rng.choice([0, 150000])})}
    return dict(people=P, benunits=B, households=H)

REFORM = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2015-01-01.2035-12-31": .5}, "gov.hmrc.child_benefit.amount.additional": {"2015-01-01.2035-12-31": 30}}

def run(year, reform):
    rng = random.Random(1000 + year)
    s = draw(rng, year)
    try: sim = Simulation(situation=s, reform=reform) if reform else Simulation(situation=s)
    except Exception as e: return f"{year} FAIL {type(e).__name__} {str(e)[:200]}"
    row = []
    for v in OUT:
        if v not in sim.tax_benefit_system.variables: row.append("-"); continue
        try: x = np.asarray(sim.calculate(v, year), float)
        except Exception as e: row.append(f"!{type(e).__name__}"); continue
        w = 1 + np.random.default_rng(7).random(len(x))
        row.append(f"{(np.round(x, 2) * w).sum():.1f}")
    return f"{year}{'R' if reform else ''} {len(s['people'])}p " + " ".join(row)

@pytest.mark.parametrize("half", range(4))
def test_table(half):
    jobs = [(y, None) for y in range(2015, 2031)] + [(2016, REFORM), (2020, REFORM), (2025, REFORM), (2026, REFORM)]
    out = [run(*j) for j in jobs[half::4]]
    rows = []
    for o in out:
        rows += [f"ZZ {o[i:i+330]}" for i in range(0, len(o), 330)]
    pytest.fail("\n" + "\n".join(rows))

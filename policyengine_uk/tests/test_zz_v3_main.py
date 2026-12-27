"""Throwaway: results without the payment, as fingerprints, on homes of many kinds."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

PAY = "low_earners_pension_payment"
RESULTS = """income_tax national_insurance household_tax household_benefits household_net_income hbai_household_net_income
hbai_household_net_income_ahc gov_spending gov_tax gov_balance universal_credit pension_credit guarantee_credit savings_credit housing_benefit
child_benefit council_tax_benefit working_tax_credit child_tax_credit income_support esa_income jsa_income winter_fuel_allowance CB_HITC
personal_pension_contributions_tax personal_allowance makes_marriage_allowance_election uses_property_allowance
benefit_cap_reduction tax_free_childcare""".split()


def homes_of(year):
    g = np.random.default_rng([year, 60606])
    u = lambda a, b: float(round(g.uniform(a, b), 2))
    people, benunits, households = {}, {}, {}

    def add(family, would):
        names = []
        for p in family:
            names.append(f"p{len(people)}")
            people[names[-1]] = {k: {year: v} for k, v in p.items()}
        benunits[f"b{len(benunits)}"] = {"members": names, "would_claim_uc": {year: would}, "would_claim_pc": {year: True}, "would_claim_housing_benefit": {year: True}}
        return names

    for h in range(90):
        names = []
        for _ in range(int(g.choice([1, 1, 1, 2, 3]))):
            old = g.random() < 0.35
            fam = []
            for _ in range(int(g.choice([1, 2]))):
                p = {"age": int(g.integers(66, 90)) if old else int(g.integers(18, 64)), "employment_income": u(0, 9_000 if old else 45_000) if g.random() < (0.4 if old else 0.8) else 0.0}
                if old:
                    p["state_pension"] = u(3_000, 11_000)
                    p["private_pension_income"] = u(0, 7_000)
                if g.random() < 0.6:
                    p["employee_pension_contributions"] = round(p["employment_income"] * u(0, 0.4), 2)
                if g.random() < 0.15:
                    p["self_employment_income"] = u(-9_000, 14_000)
                if g.random() < 0.25:
                    p["savings_interest_income"] = u(0, 6_000)
                if g.random() < 0.15:
                    p["dividend_income"] = u(0, 9_000)
                if g.random() < 0.12:
                    p["property_income"] = u(0, 5_000)
                if g.random() < 0.1:
                    p["payroll_giving"] = min(p["employment_income"], 200.0)
                fam.append(p)
            if not old:
                fam += [{"age": int(g.integers(0, 16))} for _ in range(int(g.choice([0, 0, 1, 2])))]
            names += add(fam, bool(g.random() < 0.6))
        households[f"h{h}"] = {"members": names, "region": {year: str(g.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]))}, "rent": {year: float(g.choice([0, 5_200, 9_100]))}, "council_tax": {year: 1_400.0}}
    return dict(people=people, benunits=benunits, households=households)


@pytest.mark.parametrize("part", range(4))
def test_main(part):
    out = []
    for year in range(2015 + part, 2031, 4):
        situation = homes_of(year)
        new = PAY in Simulation(situation=situation).tax_benefit_system.variables
        off = Simulation(situation=situation, reform={"gov.hmrc.pensions.low_earners_pension_payment.in_effect": {"2015-01-01.2040-01-01": False}} if new else None)
        marks = [hashlib.sha256(np.asarray(off.calculate(n, year)).astype(np.float32).tobytes()).hexdigest()[:4] for n in RESULTS]
        moved = ""
        if new:
            on = Simulation(situation=situation)
            moved = " ".join(n for n in RESULTS if not np.array_equal(np.asarray(on.calculate(n, year)), np.asarray(off.calculate(n, year))))
            rise = np.asarray(on.calculate("household_net_income", year), dtype=float) - np.asarray(off.calculate("household_net_income", year), dtype=float)
            moved = f"| moved {moved} homes {(rise > 0.005).sum()} fall {(rise < -0.005).sum()}"
        out.append(f"MN {year} people {len(situation['people'])} {hashlib.sha256(''.join(marks).encode()).hexdigest()[:8]} {''.join(marks)[:60]} {moved}")
    pytest.fail("\n".join(x[:390] for x in out), pytrace=False)

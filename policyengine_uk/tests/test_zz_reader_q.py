"""Throwaway: the same drawn households on two commits, printed for comparison."""
import base64
import json
import zlib
import numpy as np
import pytest
from policyengine_uk import Simulation

PAY = "low_earners_pension_payment"
NATIONS = ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND", "NORTH_EAST"]
VARS = """household_net_income hbai_household_net_income household_benefits gov_spending
household_market_income household_tax gov_tax income_tax national_insurance universal_credit pension_credit
housing_benefit child_benefit CB_HITC personal_pension_contributions_tax council_tax_benefit
winter_fuel_allowance personal_allowance adjusted_net_income marriage_allowance_tax_reduction
housing_benefit_non_dep_deductions benefit_cap_reduction tax_free_childcare working_tax_credit child_tax_credit
student_loan_repayments free_school_meals""".split()


def adult(rng, y, old=False):
    w = int(rng.choice([0, 9000, 12000, 12570, 12571, 13000, 14000, 16000, 50270, 60000, 100000,
                        rng.integers(0, 20000), rng.integers(0, 70000), rng.integers(40000, 170000)]))
    c = int(rng.choice([0, 600, -600, w, int(w * 0.05), int(w * 0.05), int(w * 0.5), int(w * 0.9), 3000]))
    d = {"age": int(rng.integers(66, 85)) if old else int(rng.integers(18, 66)),
         "employment_income": w, "employee_pension_contributions": c}
    if rng.random() < 0.3:
        d["personal_pension_contributions"] = int(rng.choice([500, 3600, 9000]))
    if rng.random() < 0.3:
        d["dividend_income"] = int(rng.choice([400, 9000, 60000]))
    if rng.random() < 0.3:
        d["savings_interest_income"] = int(rng.choice([300, 7000, 30000]))
    if rng.random() < 0.2:
        d["property_income"] = int(rng.choice([900, 9000, 30000]))
    if rng.random() < 0.2:
        d["self_employment_income"] = int(rng.choice([-5000, 4000, 30000]))
    if rng.random() < 0.1:
        d["gift_aid"] = 800
    if rng.random() < 0.1:
        d["other_tax_credits"] = 700
    if old:
        d["state_pension_reported"] = int(rng.choice([0, 9000, 11973]))
        d["private_pension_income"] = int(rng.choice([0, 4000, 30000]))
    return d


KINDS = ["single", "couple", "lone parent", "couple with children", "two families", "pensioners",
         "parent and grown child", "lodger"]


def homes(year, n):
    rng = np.random.default_rng(year * 3 + 1)
    people, bus, hh, kinds = {}, {}, {}, []
    for h in range(n):
        kind = KINDS[h % len(KINDS)]
        kinds.append(kind)
        groups = {"single": [(1, 0)], "couple": [(2, 0)], "lone parent": [(1, 2)], "couple with children": [(2, 1)],
                  "two families": [(2, 2), (1, 1)], "pensioners": [(2, 0)], "parent and grown child": [(2, 1), (1, 0)],
                  "lodger": [(1, 1), (1, 0)]}[kind]
        members = []
        for g, (a, k) in enumerate(groups):
            names = []
            for i in range(a):
                nm = f"p{h}_{g}_{i}"
                people[nm] = {q: {year: v} for q, v in adult(rng, year, kind == "pensioners").items()}
                names.append(nm)
            for i in range(k):
                nm = f"p{h}_{g}_c{i}"
                people[nm] = {"age": {year: int(rng.integers(0, 16))}}
                names.append(nm)
            married = a == 2 and rng.random() < 0.7
            bus[f"b{h}_{g}"] = {"members": names, "is_married": {year: bool(married)}}
            members += names
        hh[f"h{h}"] = {"members": members, "region": {year: NATIONS[h % 5]},
                       "rent": {year: int(rng.choice([0, 7000, 12000]))}}
    return {"people": people, "benunits": bus, "households": hh}, kinds


RUNS = [(2015, None), (2019, None), (2023, None), (2024, None), (2025, None), (2026, None), (2027, None), (2029, None),
        (2025, "basic")]


@pytest.mark.parametrize("year,change", RUNS)
def test_drawn(year, change):
    situation, kinds = homes(year, 160)
    reform = None
    if change:
        reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2025": 0.25}}
    sim = Simulation(situation=situation, **({"reform": reform} if reform else {}))
    vs = sim.tax_benefit_system.variables
    out = {}
    for v in VARS + [PAY]:
        if v in vs:
            out[v] = [round(float(x), 2) for x in sim.calculate(v, year, map_to="household")]
    blob = base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    pytest.fail(f"@@{year}{change or ''}@@{blob}@@", pytrace=False)


def worker(w, c, **o):
    return {"age": 40, "employment_income": w, "employee_pension_contributions": c, **o}


def test_homes_with_other_adults():
    A = worker(65000, 60000)
    kid = {"age": 5}
    rich = {"age": 45, "dividend_income": 100000}
    cases = {
        "alone with a child (1176)": [[A, kid]],
        "and a lodger on 100000 dividends (1176)": [[A, kid], [rich]],
        "and a grown child on 80000 wages (1176)": [[A, kid], [{"age": 22, "employment_income": 80000}]],
        "and a parent who paid in 60000 of 65000 (1176, 1514)": [[A, kid], [worker(65000, 60000, age=60)]],
        "partner on 70000 (1514, 0)": [[A, worker(70000, 0), kid]],
        "partner on 64000 (1176, 0)": [[A, worker(64000, 0), kid]],
        "partner on 64000 and a lodger on 100000 (1176, 0)": [[A, worker(64000, 0), kid], [rich]],
        "two families alike (1176, 1176)": [[A, kid], [A, kid]],
        "lodger with children too, 70000 all wages (1176, 0)": [[A, kid], [worker(70000, 0), kid]],
        "no child, lodger family has one (1514, 0)": [[A], [worker(70000, 0), kid]],
    }
    out = []
    for n, (label, groups) in enumerate(cases.items()):
        ppl, bus, m = {}, {}, []
        for g, grp in enumerate(groups):
            names = [f"x{g}_{i}" for i in range(len(grp))]
            ppl.update({nm: {k: {2025: v} for k, v in p.items()} for nm, p in zip(names, grp)})
            bus[f"b{g}"] = {"members": names}
            m += names
        sim = Simulation(situation={"people": ppl, "benunits": bus,
                                    "households": {"h": {"members": m, "region": {2025: "LONDON"}}}})
        has = PAY in sim.tax_benefit_system.variables
        pay = sim.calculate(PAY, 2025) if has else []
        out.append(f"{label}: payment {[round(float(x), 2) for x in pay]} charge {[round(float(x), 2) for x in sim.calculate('CB_HITC', 2025)]}")
    pytest.fail("\n".join(out), pytrace=False)

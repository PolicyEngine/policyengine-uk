"""Throwaway: prints figures. Not for the pull request."""
import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

C1 = "gov.hmrc.national_insurance.class_1"
RATE = f"{C1}.employer_scale[1].rate"
ST = f"{C1}.employer_scale[1].threshold"
UST = f"{C1}.thresholds.upper_secondary_threshold"
AUST = f"{C1}.thresholds.apprentice_upper_secondary_threshold"
DRATE = f"{C1}.directors.full_year_category_a_2022_23.employer_rate"
CAP = "gov.hmrc.national_insurance.salary_sacrifice_pension_cap"
INC = "gov.contrib.policyengine.employer_ni.employee_incidence"
EXEMPT = "gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions"
EE = f"{C1}.employee_scale[1].rate"
MIF = "gov.dwp.universal_credit.means_test.minimum_income_floor.self_employed_national_insurance"
HAIR = "gov.contrib.behavioral_responses.salary_sacrifice_broad_base_haircut_rate"
LSR = "gov.simulation.labour_supply_responses.substitution_elasticity"


def sim(people, year, reform=None, homes=None, hh=None, bu=None):
    homes = homes or [[i] for i in range(len(people))]
    return Simulation(
        situation={
            "people": {f"p{i}": {k: {year: v} for k, v in p.items()} for i, p in enumerate(people)},
            "benunits": {f"b{j}": {"members": [f"p{i}" for i in h], **{k: {year: v} for k, v in (bu or {}).items()}} for j, h in enumerate(homes)},
            "households": {f"h{j}": {"members": [f"p{i}" for i in h], **{k: {year: v} for k, v in (hh or {}).items()}} for j, h in enumerate(homes)},
        },
        reform=reform and {k: {f"{year}-01-01.2100-12-31": v} for k, v in reform.items()},
    )


E = {"age": 40, "employment_income": 30_000, "pension_contributions_via_salary_sacrifice": 6_000}
D = {**E, "is_full_year_category_a_director": True}
Y = {**E, "age": 20, "employment_income": 55_000}


def show(name, s, year, variables):
    return [f"{name} {v}: " + " ".join(f"{x:.4f}" for x in np.atleast_1d(s.calculate(v, year)).astype(float)) for v in variables]


def test_p1():
    V = ["employment_income", "adjusted_employer_cost"]
    L = []
    for name, people, reform in [
        ("cap E", [E], {CAP: 2000}),
        ("cap+drate E", [E], {CAP: 2000, DRATE: 0.16}),
        ("cap+drate E,D", [E, D], {CAP: 2000, DRATE: 0.16}),
        ("cap+rate D", [D], {CAP: 2000, RATE: 0.16}),
        ("cap+rate D,E", [D, E], {CAP: 2000, RATE: 0.16}),
        ("cap+ust E", [E], {CAP: 2000, UST: 500}),
        ("cap+ust E,Y", [E, Y], {CAP: 2000, UST: 500}),
        ("ust E,Y", [E, Y], {UST: 500}),
        ("cap+st E,Y", [E, Y], {CAP: 2000, ST: 100}),
    ]:
        try:
            L += show(name, sim(people, 2022, reform), 2022, V)
        except Exception as e:
            L.append(f'{name}: {type(e).__name__}')
    pytest.fail("\n".join(L), pytrace=False)


def test_rest():
    L = []
    L += show("18% 250k", sim([{"age": 40, "employment_income": 250_000}], 2022, {RATE: 0.18}), 2022, ["employment_income", "adjusted_employer_cost"])
    d = {"age": 40, "employment_income": 30_000, "is_full_year_category_a_director": True}
    for r in ({MIF: True}, {MIF: False}, {MIF: False, EE: 0.2}):
        L += show(f"mif {list(r.values())}", sim([{**d, "uc_minimum_income_floor_gross": 30_000}], 2023, r), 2023, ["ni_class_1_employee", "uc_minimum_income_floor_national_insurance"])
    big = {"age": 40, "employment_income": 100_000_000}
    L += show("100m D,E", sim([{**big, "is_full_year_category_a_director": True}, big], 2022), 2022, ["ni_class_1_employee", "esa_exempt_work_earnings"])
    child = [{"age": 5}, {"age": 8}]
    for flag in (True, False):
        s = sim([{**d, "is_full_year_category_a_director": flag}, *child], 2023, homes=[[0, 1, 2]], hh={"region": "LONDON", "rent": 15_000, "tenure_type": "RENT_FROM_COUNCIL"}, bu={"would_claim_uc": True})
        L += show(f"family {flag}", s, 2023, ["ni_class_1_employee", "universal_credit", "income_tax", "ni_class_1_employer"])
    ca = {"age": 40, "employment_income": 13_000, "personal_pension_contributions": 11_270, "care_hours": 40}
    s = sim([{**ca, "is_full_year_category_a_director": True}, ca], 2023, hh={"country": "ENGLAND"})
    L += show("carer D,E", s, 2023, ["carers_allowance_earnings", "is_gainfully_employed_for_carers_allowance", "carers_allowance", "household_net_income"])
    s = sim([{**d, "self_employment_income": 40_000}, {"age": 40, "employment_income": 30_000, "self_employment_income": 40_000}], 2023)
    L += show("class4 D,E", s, 2023, ["ni_class_4", "ni_class_1_employee"])
    pytest.fail("\n".join(L), pytrace=False)


def people_for(seed, n):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        pay = rng.choice([0, 9_100, 9_100.01, 12_570, 50_270, 50_269.96, 0.01, -500, round(rng.random() * 120_000, 2), round(rng.random() * 30_000, 2), 1_000_000])
        out.append({
            "age": int(rng.choice([17, 20, 21, 24, 25, 40, 66])),
            "is_apprentice": bool(rng.random() < 0.4),
            "employment_income": float(pay),
            "self_employment_income": float(rng.choice([0, 0, 20_000.55])),
            "pension_contributions_via_salary_sacrifice": float(rng.choice([0, 2_000, 2_000.01, 9_000.37])),
            "employer_pension_contributions": float(rng.choice([0, 3_333.33])),
            "employee_pension_contributions": float(rng.choice([0, 1_111.11])),
            "statutory_maternity_pay": float(rng.choice([0, 0, 4_000.4])),
        })
    return out


V = ["employer_ni_fixed_employer_cost_change", "employment_income", "baseline_employer_cost", "adjusted_employer_cost", "ni_class_1_employer", "ni_class_1_employee", "salary_sacrifice_pension_ni_employer", "salary_sacrifice_pension_ni_employee", "esa_exempt_work_earnings", "ni_class_4", "income_tax", "universal_credit", "household_net_income"]
CASES = [
    (2022, {}),
    (2023, {}),
    (2022, {RATE: 0.1717, INC: 0.6}),
    (2022, {RATE: 0.12, ST: 0, EXEMPT: False, CAP: 0}),
    (2022, {RATE: 0.33, HAIR: 0.01, CAP: 5_000}),
    (2023, {RATE: 0.2, ST: 300, CAP: 1_000}),
    (2029, {RATE: 0.17}),
    (2022, {RATE: 0.16, LSR: 0.25}),
]
OUTER = [
    (2022, {CAP: 2_000, UST: 500}),
    (2022, {CAP: 2_000, DRATE: 0.10}),
    (2022, {CAP: 2_000, DRATE: 0.10, AUST: 400, INC: 0.5}),
    (2022, {CAP: 2_000, RATE: 0.16, LSR: 0.25}),
    (2029, {UST: 500}),
    (2022, {CAP: 2_000, DRATE: 0.1505}),
    (2022, {CAP: 2_000, RATE: 0.1453}),
]


@pytest.mark.parametrize("case", range(len(CASES)))
def test_hashes(case):
    """No director: the same line must come out on main and on the repair."""
    year, reform = CASES[case]
    s = sim(people_for(case, 150), year, reform)
    pytest.fail(f"HASH {case} " + " ".join(hashlib.sha256(np.asarray(s.calculate(v, year), dtype=np.float32).tobytes()).hexdigest()[:8] for v in V), pytrace=False)


@pytest.mark.parametrize("case", range(len(OUTER)))
def test_beside(case):
    """Groups alone and together, with couples of a director and another person."""
    year, reform = OUTER[case]
    drawn = people_for(50 + case, 60)
    groups = [
        [{**p, "age": 40} for p in drawn[:20]],
        [{**p, "age": 40, "is_full_year_category_a_director": True} for p in drawn[:20]],
        [{**p, "age": 19} for p in drawn[20:40]],
        [{**p, "age": 23, "is_apprentice": True} for p in drawn[40:]],
    ]
    together = sim(sum(groups, []), year, reform)
    first, wrong, moved = 0, [], []
    for g in groups:
        alone = sim(g, year, reform)
        for v in V:
            a = together.calculate(v, year)[first : first + len(g)]
            b = alone.calculate(v, year)
            if not np.array_equal(a, b):
                wrong.append((first, v, float(np.abs(a - b).max())))
        moved.append(int((alone.calculate(V[0], year) != 0).sum()))
        first += len(g)
    # a couple: one director, one not, against each on their own
    couple = sim([D, E], year, reform, homes=[[0, 1]])
    solo = sim([D, E], year, reform)
    for v in V[:8]:
        if not np.array_equal(couple.calculate(v, year), solo.calculate(v, year)):
            wrong.append(("couple", v))
    pytest.fail(f"BESIDE {case} moved {moved} wrong {wrong}", pytrace=False)

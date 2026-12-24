"""Throwaway drawn households for the check of 2823."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
CHANGE = "employer_ni_fixed_employer_cost_change"
C1 = "gov.hmrc.national_insurance.class_1."
SPAN = "2027-04-06.2100-12-31"
PAY = "employment_income_before_lsr"
NAMES = [CHANGE, "employment_income", "baseline_employer_cost", "adjusted_employer_cost", "employer_cost", "ni_employer", "income_tax", "household_net_income"]


def formula_reform(name, f):
    new = type(name, (Variable,), dict(entity=Person, definition_period=YEAR, value_type=bool, label="x", formula=f))

    class reform(Reform):
        def apply(self):
            self.update_variable(new)

    return reform


def drop(name):
    class reform(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return reform


REFORMS = {
    "none": None,
    "uc": {"gov.dwp.universal_credit.means_test.reduction_rate": {SPAN: 0.5}},
    "rate": {C1 + "employer_scale[1].rate": {SPAN: 0.17}},
    "threshold": {C1 + "employer_scale[1].threshold": {SPAN: 175}},
    "under 25": {C1 + "secondary_zero_rate_age_limits.under_21_group": {SPAN: 25}},
    "ust": {C1 + "thresholds.upper_secondary_threshold": {SPAN: 500}},
    "pensions": {"gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions": {SPAN: False}},
    "cars": COMPANY_CAR_TAX_RISE_2030,
    "apprentices": formula_reform("is_apprentice", lambda p, t, q: p("age", t) >= 22),
    "liable": formula_reform("ni_class_1_secondary_liable", lambda p, t, q: p("age", t) < 60),
    "no age": drop("age"),
    "no cars": drop("company_car_list_price"),
    "both": (formula_reform("is_apprentice", lambda p, t, q: p("age", t) >= 22), {C1 + "employer_scale[1].rate": {SPAN: 0.16}}),
    "lsr": {"gov.simulation.labour_supply_responses.income_elasticity": {SPAN: -0.1}, C1 + "employer_scale[1].rate": {SPAN: 0.16}},
}


def draw(rng, n):
    c = rng.choice
    out = {
        "age": [float(c([15, 15.99, 16, 17, 20, 20.5, 21, 23, 24, 25, 40, 59, 60, 68])) for _ in range(n)],
        PAY: [float(c([-100, 0, 1, 30, 4_000, 5_000, 5_000 / 0.9984, 5_008.1, 9_100, 30_000, 50_270, 50_270 / 0.9984, 60_000, 130_000])) for _ in range(n)],
        "company_car_list_price": [float(c([-1, 0, 0, 1, 20_000, 50_000])) for _ in range(n)],
        "company_car_co2_emissions": [float(c([0, 30, 60, 75, 120, 300])) for _ in range(n)],
        "company_car_fuel_type": [str(c(["PETROL", "ELECTRIC", "DIESEL_NON_RDE2"])) for _ in range(n)],
        "company_car_private_fuel_provided": [bool(c([False, True])) for _ in range(n)],
        "company_car_availability": [float(c([0, 0.5, 1])) for _ in range(n)],
        "is_apprentice": [bool(c([False, True])) for _ in range(n)],
        "employer_pension_contributions": [float(c([0, 0, 1_500, 10_000])) for _ in range(n)],
        "pension_contributions_via_salary_sacrifice": [float(c([0, -5, 2_000, 2_001, 9_000])) for _ in range(n)],
    }
    if rng.random() < 0.15:
        out["ni_class_1a"] = [float(c([0, 675, 900])) for _ in range(n)]
    if rng.random() < 0.15:
        out["benefits_in_kind"] = [float(c([0, 4_500])) for _ in range(n)]
    return out


def sit(year, inputs, n, region):
    names = [f"p{i}" for i in range(n)]
    return {
        "people": {p: {k: {year: v[i]} for k, v in inputs.items()} for i, p in enumerate(names)},
        "benunits": {f"b{p}": {"members": [p]} for p in names},
        "households": {"h": {"members": names, "region": {year: region}}},
    }


def results(s, year):
    return {n: np.asarray(s.calculate(n, year)) for n in NAMES}


def late(mode, year, old, new, n, region, reform):
    keep = dict(old)
    s = Simulation(situation=sit(year, keep, n, region), reform=reform)
    if mode in ("after", "branch"):
        s.calculate("household_net_income", year)
        s.calculate("baseline_employer_cost", year)
    if mode == "clone":
        s = s.clone()
    if mode == "branch":
        s = s.get_branch("mine")
    for k in list(old):
        if (k not in new or mode == "delete") and not (k in new and list(new[k]) == list(old[k])):
            s.delete_arrays(k)
    for k, v in new.items():
        if k in old and list(old[k]) == list(v):
            continue
        s.set_input(k, year, np.array(v))
        if mode == "after" and k in ("age", "company_car_list_price"):
            s.calculate(CHANGE, year)
    return s


@pytest.mark.parametrize("block", range(8))
def test_drawn(block):
    rng = np.random.default_rng(9000 + block)
    bad, done, moved, costs = [], 0, 0, 0
    names = list(REFORMS)
    for k in range(14):
        reform_name = names[(k + 3 * block) % len(names)]
        reform = REFORMS[reform_name]
        n = int(rng.integers(1, 5))
        year = int(rng.choice([2025, 2026, 2027, 2029, 2030, 2031]))
        region = str(rng.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
        old, new = draw(rng, n), draw(rng, n)
        gone = {"no age": "age", "no cars": "company_car_list_price"}.get(reform_name)
        if gone:
            new[gone] = old[gone]
        mode = str(rng.choice(["before", "after", "clone", "branch", "delete"]))
        label = f"{block}/{k} {reform_name} {year} {region} {mode} {new}"
        try:
            whole = Simulation(situation=sit(year, new, n, region), reform=reform)
            a = results(whole, year)
            b = results(late(mode, year, old, new, n, region, reform), year)
        except Exception as e:
            bad.append(f"RAISED {type(e).__name__} {str(e)[:120]} {label}")
            continue
        done += 1
        moved += int((a[CHANGE] != 0).sum())
        for name in NAMES if reform_name != "lsr" else []:
            if not np.array_equal(a[name], b[name]):
                bad.append(f"LATE {name} {a[name]} {b[name]} {label}")
        if reform_name in ("none", "uc") or (year < 2027 and isinstance(reform, dict)):
            if (a[CHANGE] != 0).any() or (b[CHANGE] != 0).any():
                bad.append(f"NONZERO {a[CHANGE]} {b[CHANGE]} {label}")
        if reform_name != "lsr":
            # A separate simulation of current law, from the same inputs.
            law = Simulation(situation=sit(year, new, n, region))
            cost = np.asarray(law.calculate("employer_cost", year))
            pay = np.asarray(law.calculate("employment_income", year))
            tol = 0.03
            if (abs(a["baseline_employer_cost"] - cost) > tol).any():
                bad.append(f"BASE {a['baseline_employer_cost']} {cost} {label}")
            after = a["employer_cost"]
            floor = (a["employment_income"] <= 0) | (pay <= 0)
            wrong = (abs(after - cost) > tol) & ~floor
            costs += int((~floor).sum())
            if wrong.any():
                bad.append(f"COST {after} {cost} pay {a['employment_income']} {label}")
            if (floor & (pay > 0) & (after < cost - tol)).any():
                bad.append(f"FLOOR {after} {cost} {label}")
    pytest.fail(f"SUMMARY {block}: done {done}, people whose pay moved {moved}, costs compared {costs}, bad {len(bad)}\n" + "\n".join(x[:390] for x in bad[:20]))

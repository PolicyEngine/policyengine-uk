"""Throwaway: contributions from the pushed module and the changed one."""

import time
import zlib
from collections import defaultdict

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation
from policyengine_uk.tests import zz_pushed_dependencies as pushed
from policyengine_uk.utils import dependencies as changed


def person(y, **kw):
    return {k: {y: v} for k, v in kw.items()}


def ni_2023():
    y = 2023
    return y, None, {
        "people": {
            "a": person(y, age=33, employment_income=9_000),
            "b": person(y, age=6),
            "c": person(y, age=1),
        },
        "benunits": {"b": {"members": ["a", "b", "c"], "would_claim_uc": {y: False},
                           "would_claim_WTC": {y: True}, "would_claim_CTC": {y: True}}},
        "households": {"h": {"members": ["a", "b", "c"], "region": {y: "NORTHERN_IRELAND"},
                             "rent": {y: 5_200}}},
    }


def scotland_2027():
    y = 2027
    return y, None, {
        "people": {
            "a": person(y, age=45, employment_income=64_000, savings_interest_income=2_500),
            "b": person(y, age=43, self_employment_income=12_000, dividend_income=700),
            "c": person(y, age=12),
        },
        "benunits": {"b": {"members": ["a", "b", "c"]}},
        "households": {"h": {"members": ["a", "b", "c"], "region": {y: "SCOTLAND"},
                             "council_tax": {y: 1_900}}},
    }


def two_households_2026():
    y = 2026
    return y, None, {
        "people": {
            "a": person(y, age=70, state_pension_reported=7_000, private_pension_income=2_000),
            "b": person(y, age=61, employment_income=4_000, pip_dl_category="STANDARD"),
            "c": person(y, age=40, property_rental_income=9_000, property_income=9_000,
                        employment_income=30_000),
        },
        "benunits": {"b": {"members": ["a", "b"], "would_claim_uc": {y: True}},
                     "d": {"members": ["c"]}},
        "households": {
            "h": {"members": ["a", "b"], "region": {y: "WALES"}, "rent": {y: 6_000},
                  "council_tax": {y: 1_400}},
            "k": {"members": ["c"], "region": {y: "LONDON"}},
        },
    }


def reform_2025():
    y = 2025
    scenario = Scenario(
        parameter_changes={
            "gov.hmrc.income_tax.rates.uk[0].rate": {y: 0.25},
            "gov.dwp.universal_credit.means_test.reduction_rate": {y: 0.6},
        }
    )
    return y, scenario, {
        "people": {
            "a": person(y, age=29, employment_income=15_000),
            "b": person(y, age=3),
            "c": person(y, age=55, employment_income=105_000, capital_gains=9_000),
        },
        "benunits": {"b": {"members": ["a", "b"], "would_claim_uc": {y: True}},
                     "d": {"members": ["c"]}},
        "households": {
            "h": {"members": ["a", "b"], "region": {y: "NORTH_EAST"}, "rent": {y: 7_000}},
            "k": {"members": ["c"], "region": {y: "SOUTH_EAST"}},
        },
    }


CASES = [ni_2023, scotland_2027, two_households_2026, reform_2025]
SKIP = {"household_tax", "pre_budget_change_household_benefits",
        "pension_credit_assessable_capital"}


def answer(module, sim, name, y):
    try:
        return module.calculate_dependency_contributions(sim, name, y).to_dict()
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def same(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return isinstance(a, str) and isinstance(b, str)
    return a.keys() == b.keys() and all(
        np.allclose(a[k], b[k], rtol=1e-5, atol=0.01, equal_nan=True) for k in a
    )


@pytest.mark.parametrize("part", range(16))
def test_look(part):
    y, scenario, situation = CASES[part % 4]()
    net_first = part >= 8
    base = Simulation(situation=situation, scenario=scenario)
    names = sorted(
        name
        for name, v in base.tax_benefit_system.variables.items()
        if v.value_type is float and not v.is_input_variable() and name not in SKIP
        and zlib.crc32((name + "q").encode()) % 8 == part % 8
    )
    names.sort(key=lambda n: zlib.crc32((n + "x").encode()))
    if part in (0, 1, 2, 3, 8, 9, 10, 11):
        names = ["income_tax", "universal_credit", "ni_employee", "tax_credits",
                 "pension_credit", "housing_benefit", "child_benefit",
                 "council_tax_benefit"] + names
    start, count, both_raise = time.time(), 0, 0
    differ, raised = defaultdict(list), defaultdict(int)
    for name in names:
        if time.time() - start > 150:
            break
        sim = Simulation(situation=situation, scenario=scenario, trace=True)
        try:
            if net_first:
                sim.calculate("household_net_income", y)
            if not np.any(sim.calculate(name, y)) and count % 3:
                count += 1
                continue
        except Exception:
            continue
        t0 = time.time()
        old = answer(pushed, sim, name, y)
        if time.time() - t0 > 25:
            continue
        new = answer(changed, sim, name, y)
        count += 1
        if isinstance(old, str) and isinstance(new, str):
            both_raise += 1
            raised[new.replace(name, "T")[:110]] += 1
        if not same(old, new):
            kind = new[:260] if isinstance(new, str) else "NUMBERS"
            differ[kind.replace(name, "T")].append(f"{name} old {str(old)[:300]}")
    lines = [f"LOOK {part} {y} net_first {net_first}: {count} of {len(names)}, both raise {both_raise} {dict(raised)}"]
    for kind, found in differ.items():
        lines += [f"LOOK DIFFERS  {len(found)} x: {kind} :: {found[0]} ALSO {[f.split()[0] for f in found[1:6]]}"]
    pytest.fail("\n".join(lines), pytrace=False)

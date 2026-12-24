"""Throwaway: contributions from the pushed module and the changed one."""

import time
import zlib
from collections import defaultdict

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests import zz_pushed_dependencies as pushed
from policyengine_uk.utils import dependencies as changed

Y = 2026


def people(**kw):
    return {
        p: {k: {Y: v} for k, v in values.items()} for p, values in kw.items()
    }


SITUATIONS = [
    {
        "people": people(
            a=dict(age=40, employment_income=30_000, savings_interest_income=1_500),
        ),
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "region": {Y: "LONDON"}}},
    },
    {
        "people": people(
            a=dict(age=36, employment_income=22_000, employee_pension_contributions=900),
            b=dict(age=34, self_employment_income=6_000),
            c=dict(age=7),
            d=dict(age=2),
        ),
        "benunits": {
            "b": {"members": ["a", "b", "c", "d"], "would_claim_uc": {Y: True}}
        },
        "households": {
            "h": {
                "members": ["a", "b", "c", "d"],
                "region": {Y: "NORTH_WEST"},
                "rent": {Y: 9_000},
                "council_tax": {Y: 1_600},
            }
        },
    },
    {
        "people": people(
            a=dict(age=72, state_pension_reported=9_000, private_pension_income=14_000),
            b=dict(age=70, state_pension_reported=5_000, dividend_income=3_000),
        ),
        "benunits": {"b": {"members": ["a", "b"], "would_claim_pc": {Y: True}}},
        "households": {
            "h": {"members": ["a", "b"], "region": {Y: "SCOTLAND"}, "rent": {Y: 6_000}}
        },
    },
    {
        "people": people(
            a=dict(
                age=50,
                employment_income=130_000,
                capital_gains=20_000,
                property_rental_income=8_000,
                property_income=8_000,
            ),
        ),
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "region": {Y: "WALES"}}},
    },
]


def answer(module, sim, name):
    try:
        return module.calculate_dependency_contributions(sim, name, Y).to_dict()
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
    base = Simulation(situation=SITUATIONS[part % 4])
    names = sorted(
        name
        for name, v in base.tax_benefit_system.variables.items()
        if v.value_type is float
        and not v.is_input_variable()
        and zlib.crc32(name.encode()) % 16 == part
    )
    names.sort(key=lambda n: zlib.crc32((n + "x").encode()))
    if part < 4:
        names = [
            "household_net_income", "income_tax", "universal_credit", "ni_employee",
            "council_tax_benefit", "pension_credit", "esa_income", "capital_gains_tax",
            "marginal_tax_rate", "housing_benefit", "child_benefit", "hbai_household_net_income",
        ] + names
    start, count, both_raise = time.time(), 0, 0
    differ = defaultdict(list)
    for name in names:
        if time.time() - start > 230:
            break
        sim = Simulation(situation=SITUATIONS[part % 4], trace=True)
        try:
            sim.calculate(name, Y)
        except Exception:
            continue
        old, new = answer(pushed, sim, name), answer(changed, sim, name)
        count += 1
        both_raise += isinstance(old, str) and isinstance(new, str)
        if not same(old, new):
            kind = new[-150:] if isinstance(new, str) else "NUMBERS"
            if isinstance(new, dict):
                old = old if isinstance(old, str) else {
                    k: (old.get(k), new.get(k)) for k in old.keys() | new.keys()
                    if not np.allclose(old.get(k, 9e9), new.get(k, 9e9), equal_nan=True, atol=0.01)
                }
                differ[kind].append(f"{name} {str(old)[:200]}")
            else:
                differ[kind.replace(name, "T")[:150]].append(f"{name} || {new[:230]}")
    lines = [f"LOOK {part}: {count} of {len(names)}, both raise {both_raise}"]
    for kind, found in differ.items():
        lines += [f"LOOK   {len(found)} x: {found[0]} ALSO {found[1:6]}"]
    pytest.fail("\n".join(lines), pytrace=False)

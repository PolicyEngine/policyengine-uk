"""Throwaway cases for a review. Not for merging."""
import importlib
from unittest.mock import patch

import numpy as np
import pytest

from policyengine_uk import Simulation

mod = importlib.import_module("policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with")
D = "housing_benefit_non_dep_deductions"


def main_weights(benunit, period, tenants):
    claim, family, complete, weights = mod.direct_rent_weights(benunit, period)
    return claim, family, complete, weights, claim, family


def home(rents, y, extra=None, rent=12000, age=75):
    v = lambda x: {str(y): x}
    people, units = {}, {}
    for i, x in enumerate(rents):
        people[f"t{i}"] = dict(age=v(age), is_household_head=v(i == 0), is_liable_for_household_rent=v(True))
        units[f"t{i}"] = {"members": [f"t{i}"]}
        if x is not None:
            units[f"t{i}"]["benunit_rent"] = v(x)
    people["sam"] = dict(age=v(30), is_household_head=v(False), is_liable_for_household_rent=v(False))
    units["sam"] = {"members": ["sam"]}
    s = {"people": people, "benunits": units, "households": {"h": {"members": list(people), "rent": v(rent), "tenure_type": v("RENT_FROM_COUNCIL")}}}
    if extra:
        extra(s, v)
    return s


def lodger(kind, own=False):
    def f(s, v):
        s["people"]["sam"].update(rent_paid_as_lodger=v(2000), householder_rent_agreement_type=v(kind), householder_relationship=v("NOT_CLOSE_RELATIVE"))
        if own:
            s["benunits"]["sam"]["benunit_rent"] = v(2000)
    return f


def show(sim, y):
    return " ".join(f"{k} {np.round(np.array(sim.calculate(n, y), dtype=float), 2).tolist()}" for k, n in (("ded", D), ("rent", "housing_benefit_eligible_rent"), ("hb", "housing_benefit")))


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:300]}"


def test_cases():
    L = []
    for name, s in {
        "lodger pays head": home([2000, 4000, 6000], 2026, lodger("COMMERCIAL")),
        "lodger pays head, own rent given": home([2000, 4000, 6000], 2026, lodger("COMMERCIAL", True)),
        "lodger pays head, equal rents left out": home([None, None, None], 2026, lodger("COMMERCIAL", True)),
        "lodger pays head, one tenant pays all": home([0, 0, 12000], 2026, lodger("COMMERCIAL", True)),
        "monthly 333.33/666.66 against 1000": home([3999.96, 7999.92], 2026),
        "monthly 333.33/666.67 against 1000": home([3999.96, 8000.04], 2026),
        "working age 2024 private": home([3000, 9000], 2024, age=40),
        "2015": home([3000, 9000], 2015),
    }.items():
        y = int(name[-4:]) if name[-4:] == "2015" else 2024 if "2024" in name else 2026
        new = attempt(lambda: show(Simulation(situation=s), y))
        with patch.object(mod, "_hb_rent_weights", main_weights):
            old = attempt(lambda: show(Simulation(situation=s), y))
        L += [f"* {name}", "  new  " + new, "  main " + old]
    s = home([None, 12000], 2025)
    a = Simulation(situation=s)
    L.append("* 2025 [None,12000] " + show(a, 2025))
    L.append("  from its dataset " + attempt(lambda: show(Simulation(dataset=a.dataset), 2025)))
    s = home([3000, 9000], 2025)
    a = Simulation(situation=s)
    L.append("* 2025 [3000,9000] " + show(a, 2025))
    L.append("  from its dataset " + attempt(lambda: show(Simulation(dataset=a.dataset), 2025)))
    pytest.fail("\n".join(x[:390] for x in L))

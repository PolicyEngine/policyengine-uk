"""Throwaway: a few figures. Not for merging."""
import numpy as np
import pytest

from policyengine_uk import Simulation

Y = 2026
LIABLE = "benunit_is_rent_liable"


def home(tenure, ages, facts, people=None, head=0):
    v = lambda d: {k: {Y: x} for k, x in d.items()}
    names = [f"p{i}" for i in range(len(ages))]
    return Simulation(situation={
        "people": {n: v({"age": a, "state_pension": 0, "is_household_head": i == head, **((people or {}).get(i, {}))}) for i, (n, a) in enumerate(zip(names, ages))},
        "benunits": {f"f{i}": {"members": [n], **v({"would_claim_pc": False, "would_claim_uc": a < 70, "would_claim_housing_benefit": a > 70, **facts[i]})} for i, (n, a) in enumerate(zip(names, ages))},
        "households": {"h": {"members": names, **v({"tenure_type": tenure, "rent": 5_200, "region": "LONDON", "brma": "INNER_SOUTH_EAST_LONDON"})}},
    })


def show(sim):
    return [round(float(x), 2) for x in sim.calculate("housing_benefit", Y) + sim.calculate("uc_housing_costs_element", Y)]


def test_print():
    out = []
    for age in (17, 18, 19):
        out.append(f"QQ council tenant of 74 beside somebody of {age}: {show(home('RENT_FROM_COUNCIL', [74, age], [{}, {'would_claim_uc': False}]))}")
    lodger = {1: {"rent_paid_as_lodger": 1_500}}
    for facts in ([{}, {}], [{LIABLE: True}, {}], [{}, {LIABLE: True}], [{LIABLE: True}, {LIABLE: False}], [{LIABLE: False}, {}]):
        out.append(f"QQ council tenant and lodger, both 42, {[f.get(LIABLE) for f in facts]}: {show(home('RENT_FROM_COUNCIL', [42, 42], facts, lodger))}")
    sim = home("RENT_FROM_COUNCIL", [42, 42], [{LIABLE: True}, {}], lodger)
    sim.set_input(LIABLE, Y, np.array([True, False]))
    out.append(f"QQ the same, then the whole column set to True, False: {show(sim)}")
    pytest.fail("\n".join(out), pytrace=False)

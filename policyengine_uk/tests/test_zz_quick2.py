"""Throwaway: prints figures. Not for merging."""
import pytest
from policyengine_uk import Simulation

Y, L = 2026, "benunit_is_rent_liable"


def show(tenant, lodger, ages):
    v = lambda d: {k: {Y: x} for k, x in d.items()}
    old = ages[1] > 70
    unit = lambda x, old: v({"would_claim_pc": False, "would_claim_uc": not old, "would_claim_housing_benefit": old, **({} if x is None else {L: x})})
    sim = Simulation(situation={
        "people": {
            "t": v({"age": ages[0], "is_household_head": True, "state_pension": 0}),
            "l": v({"age": ages[1], "rent_paid_as_lodger": 3_900, "state_pension": 0, "is_household_head": False}),
            "s": v({"age": ages[2], "is_household_head": False}),
        },
        "benunits": {"a": {"members": ["t"], **unit(tenant, ages[0] > 70)}, "b": {"members": ["l", "s"], **unit(lodger, old)}},
        "households": {"h": {"members": ["t", "l", "s"], **v({"tenure_type": "RENT_FROM_COUNCIL", "rent": 5_200, "region": "LONDON", "brma": "INNER_SOUTH_EAST_LONDON"})}},
    })
    names = ["uc_housing_costs_element", "housing_benefit", "uc_non_dep_deductions", "LHA_allowed_bedrooms", "universal_credit"]
    return {n: [round(float(x), 2) for x in sim.calculate(n, Y)] for n in names}


def test_print():
    out = [f"QQ {a} {e}: {show(*e, a)}" for a in ((42, 45, 25), (74, 74, 40), (42, 45, 17)) for e in ((None, None), (True, None), (True, True))]
    pytest.fail("\n".join(out), pytrace=False)

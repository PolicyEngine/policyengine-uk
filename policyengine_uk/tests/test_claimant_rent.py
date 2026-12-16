"""Two claims on one bill, for every combination of liable people."""

from itertools import product

import numpy as np

from policyengine_uk import Simulation

YEAR = 2026
RENT = 12_000
PAYERS = list(product((False, True), repeat=4))


def eligible_rents(reverse):
    people, benunits, households = {}, {}, {}
    step = -1 if reverse else 1
    for h, liable in enumerate(PAYERS):
        members = [f"{role}_{h}" for role in ("tenant", "adult", "parent", "young")]
        for i in range(4)[::step]:
            people[members[i]] = {
                "age": {YEAR: (40, 26, 45, 18)[i]},
                "is_household_head": {YEAR: i == 1},
                "is_claimant_or_partner": {YEAR: i in (0, 2)},
                "is_child_or_qualifying_young_person_for_universal_credit": {
                    YEAR: i == 3
                },
                "is_liable_for_household_rent": {YEAR: liable[i]},
            }
        for unit, pair in enumerate((members[:2], members[2:])):
            benunits[f"unit_{h}_{unit}"] = {"members": pair[::step]}
        households[f"home_{h}"] = {
            "members": members[::step],
            "rent": {YEAR: RENT},
            "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
        }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    return {
        scheme: np.asarray(sim.calculate(f"{scheme}_eligible_rent", YEAR)).reshape(
            -1, 2
        )
        for scheme in ("uc", "housing_benefit")
    }


def test_claimant_rent_is_bounded_by_the_bill_and_independent_of_order():
    forward = eligible_rents(reverse=False)
    backward = eligible_rents(reverse=True)
    for scheme, rents in forward.items():
        np.testing.assert_array_equal(rents, backward[scheme])
        assert (rents.sum(axis=1) <= RENT).all()
        # UC Sch 4 paras 2 and 35 list the qualifying young person too.
        # HB regs 8 and 12B(4) cover only the claimants here. The other
        # adult's debt stays in the divisor whichever scheme is used.
        expected = []
        for tenant, adult, parent, young in PAYERS:
            count = tenant + adult + parent + young
            share = RENT / count if count else 0
            listed = parent + (young and scheme == "uc")
            expected.append([share * tenant, share * listed])
        np.testing.assert_allclose(rents, expected, atol=0.001)

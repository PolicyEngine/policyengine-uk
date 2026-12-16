"""UC Sch 4 paras 9, 10, 13–14 and 28 across independent, interleaved homes."""

from itertools import product

import numpy as np

from policyengine_uk import Simulation


def test_assignment_is_unique_and_independent_of_unit_coding_and_person_order():
    people, units, homes = {}, {}, {}
    expected = {}
    histories = ("NOT_KNOWN", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS")
    for head, history, excluded in product(range(3), histories, (None, 0, 1, 2)):
        eligible = [i for i in range(3) if i != excluded]
        # The model assumes head first, then input order. The other-occupiers
        # input requests the earliest eligible unit outside the head's family.
        first = head if head in eligible else eligible[0]
        if history == "OTHER_JOINT_OCCUPIERS":
            first = next(i for i in eligible if i != head)
        for source, reverse in ((None, False), (1, False), (1, True)):
            home = f"home{len(homes)}"
            names = [f"{home}_{i}" for i in range(4)]
            adult = names[-1]
            for i in range(3 + int(source is None)):
                members = [names[i]]
                if i == source:
                    members.append(adult)
                    if reverse:
                        members.reverse()
                units[names[i]] = {
                    "members": members,
                    "is_uc_eligible": {2026: i < 3},
                    "claims_universal_credit": {2026: i < 3},
                    "would_claim_uc_housing_costs_element": {2026: i != excluded},
                    "uc_non_dep_receives_pension_credit": {2026: False},
                }
            order = list(reversed(names)) if reverse else names
            for name in order:
                people[name] = {
                    "age": {2026: 25 if name == adult else 31},
                    "is_household_head": {2026: name == names[head]},
                    "is_claimant_or_partner": {2026: name != adult or source is None},
                    "is_liable_for_household_rent": {2026: name != adult},
                }
            people[adult]["uc_non_dependant_first_treated_by"] = {2026: history}
            homes[home] = {
                "members": order,
                "rent": {2026: 18_000},
                "tenure_type": {2026: "RENT_PRIVATELY"},
                "brma": {2026: "MAIDSTONE"},
            }
            expected[home] = (first, excluded)

    # Interleave benefit units without changing any household's internal order.
    units = dict(sorted(units.items(), key=lambda item: item[0][-1]))
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))

    def by_unit(variable):
        return dict(zip(units, sim.calculate(variable, 2026)))

    claims = dict(zip(people, sim.calculate("uc_non_dependant_claim", 2026)))
    bedrooms = by_unit("LHA_allowed_bedrooms")
    flags = by_unit("lha_renter_has_non_dependant")
    shared = by_unit("is_lha_shared_accommodation_rate_specified_renter")
    deductions = by_unit("uc_non_dep_deductions")
    housing = by_unit("uc_housing_costs_element")
    for home, (first, excluded) in expected.items():
        assert claims[f"{home}_3"] == first + 1
        for i in range(3):
            key = f"{home}_{i}"
            assert claims[key] == 0
            counts = i == first
            assert bedrooms[key] == 1 + counts
            assert flags[key] == counts
            assert shared[key] != counts
            assert np.isclose(deductions[key], 1_158.60 * counts, atol=0.01)
            # The same award for all three codings. £6,000 less one whole
            # contribution, or the Maidstone shared rate of £444.83 × 12.
            award = 4_841.40 if counts else 5_337.96
            assert np.isclose(housing[key], 0 if i == excluded else award, atol=0.01)

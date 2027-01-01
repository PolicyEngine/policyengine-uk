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


def test_only_the_tenancy_of_the_claimants_home_decides_who_counts_whom():
    """A rent-free period, the home an absent child stays in, and recording a
    joint tenant by a share or by a flag change no claim (paras 1, 9 and 11).
    In a home the head owns there is no tenancy, so a share changes nothing."""
    people, units, homes, cases = {}, {}, {}, {}
    histories = ("NOT_KNOWN", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS")
    tenures = ("RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT")
    for tenure, history, by_share, rent, away, away_rent, away_tenure in product(
        tenures,
        histories,
        (True, False),
        (0, 12_000),
        (False, True),
        (0, 8_000),
        tenures,
    ):
        owned = tenure == "OWNED_OUTRIGHT"
        if (owned and rent) or (not away and (away_rent or away_tenure != tenures[0])):
            continue
        home = f"home{len(homes)}"
        head, tenant, adult, child, gran = (f"{home}_{i}" for i in range(5))
        for name, age in (
            (head, 31),
            (tenant, 48),
            (adult, 25),
            (child, 7),
            (gran, 71),
        ):
            people[name] = {
                "age": {2026: age},
                "is_household_head": {2026: name in (head, gran)},
                "is_claimant_or_partner": {2026: name in (head, tenant, gran)},
            }
        people[adult]["uc_non_dependant_first_treated_by"] = {2026: history}
        for name, members in ((head, [head]), (tenant, [tenant, adult, child])):
            units[name] = {
                "members": members,
                "is_uc_eligible": {2026: True},
                "claims_universal_credit": {2026: True},
            }
        units[gran] = {
            "members": [gran],
            "is_uc_eligible": {2026: False},
            "claims_universal_credit": {2026: False},
        }
        if by_share:
            units[head]["share_of_household_rent"] = {2026: 0.5}
            units[tenant]["share_of_household_rent"] = {2026: 0.5}
        elif not owned:
            units[tenant]["liable_for_share_of_household_rent"] = {2026: True}
        homes[home] = {
            "members": [head, tenant, adult] + [child] * (not away),
            "rent": {2026: rent},
            "tenure_type": {2026: tenure},
            "brma": {2026: "MAIDSTONE"},
        }
        homes[f"{home}_away"] = {
            "members": [gran] + [child] * away,
            "rent": {2026: away_rent},
            "tenure_type": {2026: away_tenure},
            "brma": {2026: "MAIDSTONE"},
        }
        cases[head, tenant, adult] = owned, history == histories[2]

    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    claims = dict(zip(people, sim.calculate("uc_non_dependant_claim", 2026)))
    bedrooms = dict(zip(units, sim.calculate("LHA_allowed_bedrooms", 2026)))
    deductions = dict(zip(units, sim.calculate("uc_non_dep_deductions", 2026)))
    for (head, tenant, adult), (owned, tenant_first) in cases.items():
        assert claims[tenant] == 0
        # One room for the tenant, one for the child and, in the claim that
        # counts them or with no tenancy at all, one for the adult.
        if owned:
            assert claims[adult] == 0
            assert bedrooms[tenant] == 3
            continue
        assert claims[adult] == 1 + tenant_first
        assert bedrooms[head] == 1 + (not tenant_first)
        assert bedrooms[tenant] == 2 + tenant_first
        for unit, counts in ((head, not tenant_first), (tenant, tenant_first)):
            assert np.isclose(deductions[unit], 1_158.60 * counts, atol=0.01)


def test_child_history_selects_only_a_claim_counting_a_responsible_adult():
    head, other = "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"
    people, units, homes, expected = {}, {}, {}, {}
    for reverse, history, one_parent in product(
        (False, True), (head, other, "NOT_KNOWN"), (False, True)
    ):
        home = str(len(homes))
        a, b, p, q, c = names = [home + suffix for suffix in "abpqc"]
        tenants = [b, a] if reverse else [a, b]
        for name in reversed(names) if reverse else names:
            people[name] = {
                "age": {2026: 4 if name == c else 40},
                "is_household_head": {2026: name == a},
                "is_claimant_or_partner": {2026: name != c},
                "is_parent": {2026: name in (p, q)},
            }
        for name, first in (
            (p, head),
            (q, head if one_parent else other),
            (c, history),
        ):
            people[name]["uc_non_dependant_first_treated_by"] = {2026: first}
        for name in [*tenants, p]:
            units[name] = {
                "members": [name] if name != p else [p, q, c],
                "is_uc_eligible": {2026: name != p},
                "claims_universal_credit": {2026: name != p},
                "liable_for_share_of_household_rent": {2026: name == b},
            }
        homes[home] = {
            "members": names,
            "rent": {2026: 27_000},
            "tenure_type": {2026: "RENT_PRIVATELY"},
            "brma": {2026: "MAIDSTONE"},
        }
        # Para 9(2)(f),(g). If both parents count with Ava, Ben cannot
        # count the child. Without history the first eligible claim wins.
        target = a if one_parent else {head: a, other: b}.get(history, tenants[0])
        expected[c] = tenants.index(target) + 1

    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    claims = dict(zip(people, sim.calculate("uc_non_dependant_claim", 2026)))
    for child, slot in expected.items():
        assert claims[child] == slot


def test_returning_to_named_parent_when_partner_has_no_tenancy():
    people, units, homes, awards = {}, {}, {}, {}
    for reverse, pat_role in product((False, True), (None, False, True)):
        home = str(len(homes))
        a, b, p, q = names = [home + suffix for suffix in "abpq"]
        for name, age in zip(names, (48, 49, 25, 26)):
            people[name] = {
                "age": {2026: age},
                "is_household_head": {2026: name == a},
                "is_away_on_armed_forces_operations": {2026: name == p},
            }
            if name != p or pat_role is not None:
                people[name]["is_claimant_or_partner"] = {2026: name != p or pat_role}
            if name in (p, q):
                people[name]["uc_non_dependant_first_treated_by"] = {
                    2026: "HOUSEHOLD_HEAD_FAMILY"
                }
        for name in [b, a, p] if reverse else [a, b, p]:
            units[name] = {
                "members": ([q, p] if reverse else [p, q]) if name == p else [name],
                "is_uc_eligible": {2026: name != p},
                "claims_universal_credit": {2026: name != p},
                "liable_for_share_of_household_rent": {2026: name == b},
            }
        homes[home] = {
            "members": names,
            "rent": {2026: 27_000},
            "tenure_type": {2026: "RENT_PRIVATELY"},
            "brma": {2026: "MAIDSTONE"},
        }
        # Paras 11(5)(d), 16(2)(j). Only Quinn contributes £96.55 a month.
        awards[a] = 13_500 - 12 * 96.55
        awards[b] = 12 * 750
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    housing = dict(zip(units, sim.calculate("uc_housing_costs_element", 2026)))
    for unit, amount in awards.items():
        assert np.isclose(housing[unit], amount, atol=0.001, rtol=0)

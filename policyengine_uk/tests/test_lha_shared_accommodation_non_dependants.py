"""Shared-rate flags for joint tenants with young relatives in their units."""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

TENANTS = ("head", "sharer")
UC = "lha_renter_has_non_dependant"
HB = "housing_benefit_has_non_dependant"
SCHEMES = (
    (UC, "LHA_allowed_bedrooms", "uc_non_dep_deductions"),
    (HB, "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_non_dep_deductions"),
)
AGES = st.lists(st.integers(14, 22), max_size=4)


@pytest.fixture(scope="module")
def template():
    return Simulation(situation={"people": {"tenant": {"age": {2025: 33}}}})


def results(
    template,
    families,
    shared,
    before_september=False,
    before_cb_terminal=False,
    reverse_people=False,
    reverse_tenants=False,
):
    people, units = {}, {}
    for tenant, ages in zip(TENANTS, families):
        people[tenant] = {
            "age": 33,
            "is_claimant_or_partner": True,
            "is_household_head": tenant == "head",
        }
        members = [tenant]
        for i, age in enumerate(ages):
            name = f"{tenant}_relative_{i}"
            people[name] = {
                "age": age,
                "is_male": True,
                "is_claimant_or_partner": False,
                "is_household_head": False,
                "current_education": "NOT_IN_EDUCATION",
                "is_before_first_september_following_16th_birthday": (
                    age == 16 and before_september
                ),
                "is_before_child_benefit_terminal_date": (
                    16 <= age <= 19 and before_cb_terminal
                ),
            }
            members.append(name)
        units[tenant] = {
            "members": members[::-1] if reverse_people else members,
            "liable_for_share_of_household_rent": tenant == "sharer",
            "is_uc_eligible": True,
            "claims_universal_credit": True,
        }
        if not shared:
            units[tenant]["non_dependant_normally_resides_with"] = (
                "HOUSEHOLD_HEAD_FAMILY" if tenant == "head" else "OTHER_JOINT_OCCUPIERS"
            )
    if reverse_people:
        people = dict(reversed(people.items()))
    if reverse_tenants:
        units = dict(reversed(units.items()))
    home = {"members": list(people), "rent": 12_000, "tenure_type": "RENT_PRIVATELY"}
    sim = template.clone(clone_tax_benefit_system=False)
    sim.build_from_situation(
        {"people": people, "benunits": units, "households": {"home": home}}
    )
    ids = list(sim.populations["benunit"].ids)
    return {
        variable: dict(zip(ids, sim.calculate(variable, 2025)))
        for scheme in SCHEMES
        for variable in scheme
    }


@settings(max_examples=15, deadline=None, derandomize=True)
@given(st.tuples(AGES, AGES), st.booleans(), st.booleans())
@example(([16], [14, 15]), True, False)
@example(([14, 16], [22]), False, True)
@example(([19, 21], []), True, False)
def test_flags_agree_with_rooms_and_deductions_in_any_order(
    template, families, shared, before_september
):
    args = (template, families, shared, before_september)
    original = results(*args)
    assert results(*args, reverse_people=True) == original
    assert results(*args, reverse_tenants=True) == original

    household_ages = families[0] + families[1]
    for tenant, ages in zip(TENANTS, families):
        # UC Sch 4 para 10 and HB reg 13D(3). One tenant, same-sex children
        # sharing in pairs and one room per qualifying young person. These
        # school leavers qualify only before September (UC reg 5, HB reg 19).
        children = sum(age < 16 for age in ages)
        young = ages.count(16) if before_september else 0
        family_rooms = 1 + (children + 1) // 2 + young
        for flag, rooms, deductions in SCHEMES:
            # Only one UC claim can count each non-dependant, by default the
            # head's (Sch 4 para 9(2)(f)). In HB each tenant counts everyone
            # they live with (regs 3, 13D(12) and 74(5)).
            if flag == UC:
                residents = household_ages if tenant == "head" else []
            else:
                residents = household_ages if shared else ages
            non_deps = sum(age >= (17 if before_september else 16) for age in residents)
            assert original[rooms][tenant] == family_rooms + non_deps
            assert original[flag][tenant] == (original[rooms][tenant] > family_rooms)
            # No exemptions other than age (UC Sch 4 para 16, HB reg 74).
            threshold = 21 if flag == UC else 18
            assert (original[deductions][tenant] > 0) == any(
                age >= threshold for age in residents
            )
            if original[deductions][tenant] > 0:
                assert original[flag][tenant]


@settings(max_examples=8, deadline=None, derandomize=True)
@given(st.integers(16, 19), st.lists(st.integers(14, 15), max_size=3), st.booleans())
def test_uc_ignores_housing_benefit_young_person_status(
    template, age, siblings, shared
):
    # Only the Child Benefit terminal date changes (reg 7, HB reg 19).
    # The school leaver remains a UC non-dependant under Sch 4 para 9.
    families = ([*siblings, age], [14])
    before = results(template, families, shared, before_cb_terminal=True)
    after = results(template, families, shared, before_cb_terminal=False)
    assert not before[HB]["head"] and after[HB]["head"]
    assert before[UC] == after[UC] == {"head": True, "sharer": False}


@settings(max_examples=12, deadline=None, derandomize=True)
@given(st.integers(2, 3), st.integers(16, 24), st.booleans())
@example(3, 17, False)
@example(2, 18, True)
def test_exclusion_only_affects_the_tenant_it_applies_to(template, count, age, reverse):
    # HB reg 3(2)(a), (e)(i). A young commercial payer belongs to Ruth's
    # family while in school. For an adult, vary the payment to Jo instead.
    # Keep the deduction shares fixed (reg 74(5)). Under 18 there is no
    # deduction, and the adult lives only with the other tenants.
    tenants = ("jo", "ruth", "lee")[:count]
    young = age < 18
    excluded_for = "ruth" if young else "jo"

    def other_claims(exclusion):
        people = {
            tenant: {
                "age": {2026: 33},
                "is_household_head": {2026: tenant == "jo"},
                "is_claimant_or_partner": {2026: True},
            }
            for tenant in tenants
        }
        units = {
            tenant: {
                "members": [tenant],
                "liable_for_share_of_household_rent": {2026: tenant != "jo"},
            }
            for tenant in tenants
        }
        units["ruth"]["members"].append("sam")
        if not young:
            units["ruth"]["non_dependant_normally_resides_with"] = {
                2026: "OTHER_JOINT_OCCUPIERS"
            }
        people["sam"] = {
            "age": {2026: age},
            "is_claimant_or_partner": {2026: False},
            "is_before_first_september_following_16th_birthday": {2026: False},
            "current_education": {
                2026: "UPPER_SECONDARY" if young and exclusion else "NOT_IN_EDUCATION"
            },
        }
        if young or exclusion:
            people["sam"].update(
                rent_paid_as_lodger={2026: 5200},
                householder_relationship={2026: "NOT_CLOSE_RELATIVE"},
                householder_rent_agreement_type={2026: "COMMERCIAL"},
            )
        if reverse:
            units = dict(reversed(units.items()))
            people = dict(reversed(people.items()))
        home = {
            "members": list(people),
            "rent": {2026: 15600},
            "tenure_type": {2026: "RENT_PRIVATELY"},
        }
        sim = template.clone(clone_tax_benefit_system=False)
        sim.build_from_situation(
            {"people": people, "benunits": units, "households": {"home": home}}
        )
        return {
            (tenant, variable): value
            for variable in SCHEMES[1]
            for tenant, value in zip(units, sim.calculate(variable, 2026))
            if tenant != excluded_for
        }

    assert other_claims(True) == other_claims(False)

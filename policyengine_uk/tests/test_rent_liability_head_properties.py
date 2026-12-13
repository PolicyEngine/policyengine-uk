"""Rent and housing support when the household head does not claim."""

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import Reform
from test_rent_of_sharers_boarders_and_lodgers_properties import (
    build as build_sharer_households,
)
from test_rent_of_sharers_boarders_and_lodgers_properties import (
    population as sharer_households,
)

from policyengine_uk import Simulation
from policyengine_uk.model_api import BenUnit, Person, Variable, add, where
from policyengine_uk.model_api import YEAR as YEAR_PERIOD

YEAR = 2025
PROPERTY_SETTINGS = settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
HOUSING_OUTPUTS = (
    "is_liable_for_household_rent",
    "share_of_household_rent",
    "personal_rent",
    "benunit_rent",
    "benunit_is_rent_liable",
    "is_benefit_unit_non_dependant_for_universal_credit",
    "is_benefit_unit_non_dependant_for_legacy_benefits",
    "uc_non_dependants_counted",
    "LHA_allowed_bedrooms",
    "LHA_additional_bedrooms",
    "LHA_category",
    "uc_non_dep_deductions",
    "uc_housing_costs_element",
    "housing_benefit_eligible",
    "housing_benefit_LHA_allowed_bedrooms",
    "housing_benefit_LHA_additional_bedrooms",
    "housing_benefit_LHA_category",
    "housing_benefit_non_dep_deductions",
    "housing_benefit_entitlement",
    "housing_benefit_pre_benefit_cap",
)
OTHER_READERS = (
    "is_non_dependant_of_household_head",
    "uc_non_dep_receives_pension_credit",
    "housing_benefit_has_non_dependant",
    "housing_benefit_severe_disability_premium_applies",
    "has_non_dependant_for_severe_disability_premium",
    "council_tax_reduction_claimant_benunit",
    "council_tax_reduction_non_dep_deductions",
)


def family_with_adult_child(age, rent, claims_uc, child_heads_home):
    return {
        "people": {
            "mother": {
                "age": 45,
                "is_parent": True,
                "is_claimant_or_partner": True,
                "is_household_head": not child_heads_home,
                "housing_benefit_reported": 0 if claims_uc else 100,
            },
            "child": {
                "age": age,
                "current_education": "NOT_IN_EDUCATION",
                "is_claimant_or_partner": False,
                "is_household_head": child_heads_home,
            },
        },
        "benunits": {
            "family": {
                "members": ["mother", "child"],
                "would_claim_uc": claims_uc,
            }
        },
        "households": {
            "home": {
                "members": ["mother", "child"],
                "rent": rent,
                "tenure_type": "RENT_PRIVATELY",
                "brma": "MAIDSTONE",
            }
        },
    }


def value(sim, variable):
    return np.asarray(sim.calculate(variable, YEAR))


def claimant_rent_liability(sim):
    claimant_or_partner = value(sim, "is_claimant_or_partner")
    liable = value(sim, "is_liable_for_household_rent")
    pays_householder = value(sim, "pays_rent_to_householder")
    return sim.map_result(
        claimant_or_partner & (liable | pays_householder),
        "person",
        "benunit",
        how="any",
    )


@st.composite
def households_with_supplied_liability(draw):
    if draw(st.booleans()):
        population = draw(sharer_households)
        situation, _ = build_sharer_households(population)
        for i, household in enumerate(population):
            if not household["others"]:
                continue
            lodger = f"h{i}_nonclaimant_lodger"
            situation["people"][lodger] = {
                "age": draw(st.integers(20, 60)),
                "is_claimant_or_partner": False,
            }
            situation["benunits"][f"h{i}_f0"]["members"].append(lodger)
            situation["households"][f"h{i}"]["members"].append(lodger)
    else:
        situation = family_with_adult_child(
            draw(st.integers(20, 29)),
            draw(st.integers(0, 18_000)),
            False,
            draw(st.booleans()),
        )
    for person in situation["people"].values():
        person["is_liable_for_household_rent"] = draw(st.booleans())
        if not person["is_claimant_or_partner"] and person["age"] >= 18:
            person["rent_paid_as_lodger"] = draw(st.integers(0, 6_000))
    return situation


def sole_son_tenancy():
    situation = family_with_adult_child(20, 10_400, False, True)
    situation["people"]["mother"].update(
        housing_benefit_reported=1, is_liable_for_household_rent=False
    )
    situation["people"]["child"]["is_liable_for_household_rent"] = True
    return situation


@PROPERTY_SETTINGS
@given(households_with_supplied_liability())
@example(sole_son_tenancy())
def test_positive_housing_benefit_requires_claimant_or_partner_liability(situation):
    sim = Simulation(situation=situation)
    positive_award = value(sim, "housing_benefit_pre_benefit_cap") > 0
    assert claimant_rent_liability(sim)[positive_award].all()


def test_personal_rent_labels_gross_attribution_even_without_liability():
    situation = family_with_adult_child(20, 10_400, True, True)
    for person in situation["people"].values():
        person["is_liable_for_household_rent"] = False
    sim = Simulation(situation=situation)
    assert value(sim, "personal_rent").tolist() == [0, 10_400]
    assert (
        sim.tax_benefit_system.variables["personal_rent"].label
        == "Rent attributed to this person"
    )


@PROPERTY_SETTINGS
@given(
    st.integers(18, 34),
    st.booleans(),
    st.lists(
        st.tuples(st.integers(20, 60), st.booleans(), st.booleans(), st.booleans()),
        min_size=1,
        max_size=2,
    ),
)
@example(
    claimant_age=30,
    claimant_liable=True,
    other_adults=[(24, True, True, False), (30, False, False, False)],
)
@example(
    claimant_age=30,
    claimant_liable=True,
    other_adults=[(24, True, True, True), (30, True, True, False)],
)
def test_in_unit_readers_apply_each_schemes_non_dependant_exclusion(
    claimant_age, claimant_liable, other_adults
):
    people = {
        "claimant": {
            "age": claimant_age,
            "is_household_head": True,
            "current_education": "NOT_IN_EDUCATION",
            "is_claimant_or_partner": True,
            "is_liable_for_household_rent": claimant_liable,
            "pip_dl": 5_000,
        }
    }
    uc_non_dependants = [False]
    hb_non_dependants = [False]
    for i, (age, liable, joint_occupation, excluded_from_liability) in enumerate(
        other_adults
    ):
        jointly_liable = claimant_liable and liable and joint_occupation
        people[f"adult_{i}"] = {
            "age": age,
            "current_education": "NOT_IN_EDUCATION",
            "is_claimant_or_partner": False,
            "is_liable_for_household_rent": liable,
            "housing_benefit_is_jointly_liable_with_claimant": jointly_liable,
        }
        if liable and excluded_from_liability:
            people[f"adult_{i}"]["housing_benefit_rent_liability_status"] = (
                "TREATED_AS_NOT_LIABLE"
            )
        uc_non_dependants.append(not liable)
        hb_non_dependants.append(not jointly_liable or excluded_from_liability)
    members = list(people)
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": members, "would_claim_uc": False}},
            "households": {
                "home": {
                    "members": members,
                    "rent": 10_400,
                    "tenure_type": "RENT_PRIVATELY",
                    "brma": "MAIDSTONE",
                }
            },
        }
    )
    assert value(sim, "lha_renter_has_non_dependant").item() == any(uc_non_dependants)
    assert value(sim, "housing_benefit_has_non_dependant").item() == any(
        hb_non_dependants
    )
    assert (
        value(sim, "is_benefit_unit_non_dependant_for_universal_credit").tolist()
        == uc_non_dependants
    )
    assert (
        value(sim, "is_benefit_unit_non_dependant_for_legacy_benefits").tolist()
        == hb_non_dependants
    )
    assert value(sim, "housing_benefit_severe_disability_premium_applies").item() == (
        not any(hb_non_dependants)
    )


@PROPERTY_SETTINGS
@given(st.integers(20, 29), st.integers(3_000, 18_000), st.booleans())
@example(age=20, rent=10_400, claims_uc=True)
@example(age=21, rent=14_000, claims_uc=True)
def test_nonclaiming_head_keeps_the_rent_on_the_claimant(age, rent, claims_uc):
    claimant_head, child_head = [
        Simulation(situation=family_with_adult_child(age, rent, claims_uc, child_heads))
        for child_heads in (False, True)
    ]
    for variable in HOUSING_OUTPUTS:
        np.testing.assert_array_equal(
            value(child_head, variable),
            value(claimant_head, variable),
            err_msg=variable,
        )
    assert value(child_head, "is_liable_for_household_rent").tolist() == [True, False]
    assert value(child_head, "personal_rent").tolist() == [rent, 0]
    for variable in (
        "is_benefit_unit_non_dependant_for_universal_credit",
        "is_benefit_unit_non_dependant_for_legacy_benefits",
    ):
        assert value(child_head, variable).tolist() == [False, True]
    assert value(child_head, "LHA_allowed_bedrooms").item() == 2
    assert value(child_head, "housing_benefit_LHA_allowed_bedrooms").item() == 2
    assert value(child_head, "housing_benefit_eligible").item() == (not claims_uc)
    # UC Sch 4 paras 13, 14 and 16, and HB reg 74(1)(b). The child
    # has no earnings, no exemption from the Housing Benefit deduction
    # and no Universal Credit contribution before age 21 or without a claim.
    uc_contribution = 93.02 * 12 if claims_uc and age >= 21 else 0
    hb_deduction = 19.65 * 52
    np.testing.assert_allclose(
        value(child_head, "uc_non_dep_deductions"), uc_contribution, atol=0.01
    )
    np.testing.assert_allclose(
        value(child_head, "housing_benefit_non_dep_deductions"), hb_deduction, atol=0.01
    )
    np.testing.assert_allclose(
        value(child_head, "uc_housing_costs_element"),
        min(rent, 905 * 12) - uc_contribution,
        atol=0.01,
    )
    np.testing.assert_allclose(
        value(child_head, "housing_benefit_entitlement"),
        min(rent, 208.27 * 52) - hb_deduction,
        atol=0.01,
    )


@PROPERTY_SETTINGS
@given(st.integers(67, 89), st.integers(3_000, 18_000), st.booleans())
@example(age=70, rent=10_400, shares_rent=False)
@example(age=70, rent=10_400, shares_rent=True)
def test_housing_benefit_requires_a_rent_liability(age, rent, shares_rent):
    situation = family_with_adult_child(20, rent, False, True)
    situation["people"]["pensioner"] = {
        "age": age,
        "is_claimant_or_partner": True,
        "is_household_head": False,
    }
    situation["benunits"]["other_family"] = {
        "members": ["pensioner"],
        "liable_for_share_of_household_rent": shares_rent,
        "would_claim_uc": False,
    }
    situation["households"]["home"]["members"].append("pensioner")
    sim = Simulation(situation=situation)
    assert value(sim, "housing_benefit_eligible").tolist() == [True, shares_rent]
    assert value(sim, "is_liable_for_household_rent").tolist() == [
        True,
        False,
        shares_rent,
    ]
    share = [0.5, 0.5] if shares_rent else [1, 0]
    assert value(sim, "share_of_household_rent").tolist() == share
    np.testing.assert_allclose(value(sim, "benunit_rent"), rent * np.array(share))


# The reform restores four formulas from e6909e8de3194732e3e987c663a07665dfc5cd84.
# It keeps the current award readers and other_family_non_dependants helper.
# That helper differs from base for an LHA foster child aged 16 or 17 who heads
# the household or owes rent. The generator creates no LHA foster children.
class personal_rent(Variable):
    value_type = float
    entity = Person
    label = "Rent attributed to this person"
    definition_period = YEAR_PERIOD

    def formula(person, period, parameters):
        rent = person.household("rent", period)
        share = person.benunit("share_of_household_rent", period)
        household_head = person("is_resolved_household_head", period)
        head_family = person.benunit("benunit_contains_household_head", period)
        holder = where(head_family, household_head, person("is_benunit_head", period))
        paid_to_householder = add(
            person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"]
        )
        return rent * share * holder + paid_to_householder


class is_benefit_unit_non_dependant_for_universal_credit(Variable):
    value_type = bool
    entity = Person
    label = "In-unit non-dependant for Universal Credit"
    definition_period = YEAR_PERIOD

    def formula(person, period, parameters):
        return (
            ~person("is_child_for_universal_credit", period)
            & ~person("is_claimant_or_partner", period)
            & ~person("is_qualifying_young_person_for_universal_credit", period)
            & ~person("is_resolved_household_head", period)
            & ~person("pays_rent_to_householder", period)
            & ~person("is_lha_foster_child", period)
        )


class is_benefit_unit_non_dependant_for_legacy_benefits(Variable):
    value_type = bool
    entity = Person
    label = "In-unit non-dependant for Housing Benefit"
    definition_period = YEAR_PERIOD

    def formula(person, period, parameters):
        return (
            ~person("is_claimant_or_partner", period)
            & ~person("is_child_or_qualifying_young_person_for_child_benefit", period)
            & ~person("is_resolved_household_head", period)
            & ~person("pays_rent_to_householder", period)
        )


class housing_benefit_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Eligible for Housing Benefit"
    definition_period = YEAR_PERIOD

    def formula(benunit, period, parameters):
        pension_age = benunit("meets_pension_credit_age_conditions", period) & ~benunit(
            "left_pension_route_at_legacy_closure", period
        )
        already_claiming = add(benunit, period, ["housing_benefit_reported"]) > 0
        claiming_uc = benunit("claims_universal_credit", period)
        migrated = benunit("legacy_benefits_closed", period)
        continuing_award = already_claiming & ~claiming_uc & ~migrated
        accommodation = benunit("in_specified_or_temporary_accommodation", period)
        social = benunit.any(benunit.members("in_social_housing", period))
        renting = benunit("benunit_is_renting", period)
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        capital = benunit("housing_benefit_assessable_capital", period)
        hb_capital = parameters(period).gov.dwp.housing_benefit.means_test.capital
        limit = where(
            pension_age_regulations,
            hb_capital.pension_age.limit,
            hb_capital.working_age.limit,
        )
        return (
            (pension_age | continuing_award | accommodation)
            & (social | renting)
            & (capital <= limit)
        )


class household_head_at_base(Reform):
    def apply(self):
        self.update_variable(personal_rent)
        self.update_variable(is_benefit_unit_non_dependant_for_universal_credit)
        self.update_variable(is_benefit_unit_non_dependant_for_legacy_benefits)
        self.update_variable(housing_benefit_eligible)


@PROPERTY_SETTINGS
@given(sharer_households, st.integers(20, 29), st.booleans())
def test_claimant_or_partner_heads_keep_base_results(population, age, partner_heads):
    situation, _ = build_sharer_households(population)
    for i, family in enumerate(population):
        head_unit = situation["benunits"][f"h{i}_head"]
        if partner_heads and len(family["head_adults"]) == 2:
            first, second = head_unit["members"][:2]
            situation["people"][first]["is_household_head"] = False
            situation["people"][second]["is_household_head"] = True
        child = f"h{i}_adult_child"
        situation["people"][child] = {
            "age": age,
            "is_claimant_or_partner": False,
            "current_education": "NOT_IN_EDUCATION",
        }
        head_unit["members"].append(child)
        situation["households"][f"h{i}"]["members"].append(child)
    current = Simulation(situation=situation)
    base = Simulation(situation=situation, reform=household_head_at_base)
    assert not value(current, "is_lha_foster_child").any()
    claimant_liable = claimant_rent_liability(current)
    for variable in HOUSING_OUTPUTS + OTHER_READERS:
        current_result, base_result = value(current, variable), value(base, variable)
        if variable == "housing_benefit_eligible":
            assert not current_result[~claimant_liable].any()
            current_result = current_result[claimant_liable]
            base_result = base_result[claimant_liable]
        np.testing.assert_array_equal(current_result, base_result, err_msg=variable)


@PROPERTY_SETTINGS
@given(sharer_households)
def test_household_rent_shares_sum_to_one_where_someone_is_liable(population):
    situation, _ = build_sharer_households(population)
    for i in range(len(population)):
        first = f"h{i}_head_adult_0"
        situation["people"][first]["is_household_head"] = False
        child = f"h{i}_adult_child"
        situation["people"][child] = {
            "age": 20,
            "is_claimant_or_partner": False,
            "is_household_head": True,
        }
        situation["benunits"][f"h{i}_head"]["members"].append(child)
        situation["households"][f"h{i}"]["members"].append(child)
    sim = Simulation(situation=situation)
    shares = sim.calculate("share_of_household_rent", YEAR, map_to="household")
    liable = sim.calculate("is_liable_for_household_rent", YEAR, map_to="household") > 0
    assert liable.all()
    np.testing.assert_allclose(shares[liable], 1, atol=1e-6)

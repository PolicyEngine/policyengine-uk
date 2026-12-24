"""English council-tax liability from verified interests and statutory facts.

Positive disregard categories mean the complete applicable statutory conditions
were verified externally. Course stage, disability receipts and CTR eligibility
are not substitutes for those facts.
"""

import copy

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation

LIABLE = "council_tax_reduction_liable_person"
INTEREST = "council_tax_resident_interest"
DISREGARD = "council_tax_liability_disregard_category"
F = "FREEHOLDER"
L = "NON_INFERIOR_LEASEHOLDER"
T = "STATUTORY_SECURE_OR_INTRODUCTORY_TENANT"
C = "CONTRACTUAL_LICENSEE"
R = "RESIDENT_ONLY"
U = "UNKNOWN"
N = "NOT_DISREGARDED"
S = "STUDENTS_ETC"
M = "SEVERELY_MENTALLY_IMPAIRED"
YEAR = 2026


def situation(
    interests, categories, *, ages=None, groups=None, country="ENGLAND", year=YEAR
):
    count = len(interests)
    assert len(categories) == count
    ages = list(ages) if ages is not None else [40] * count
    assert len(ages) == count
    groups = groups if groups is not None else [[i] for i in range(count)]
    people = {
        f"p{i}": {
            "age": {year: ages[i]},
            "is_household_head": {year: i == 0},
            INTEREST: {year: interests[i]},
            DISREGARD: {year: categories[i]},
        }
        for i in range(count)
    }
    benunits = {
        f"b{i}": {
            "members": [f"p{member}" for member in members],
            "would_claim_uc": {year: False},
        }
        for i, members in enumerate(groups)
    }
    return {
        "people": people,
        "benunits": benunits,
        "households": {
            "home": {
                "members": list(people),
                "country": {year: country},
                "local_authority": {year: "MERTON"},
                "council_tax": {year: 1800},
            }
        },
    }


def flags(s):
    return s.calculate(LIABLE, YEAR)


def native_student_owner(age, authority):
    data = situation([F, F], [S, N], ages=[age, 42])
    data["people"]["p0"].update(
        {
            "current_education": {YEAR: "POST_SECONDARY"},
            "in_FE": {YEAR: True},
            "is_in_full_time_education": {YEAR: True},
        }
    )
    data["benunits"]["b0"]["would_claim_council_tax_reduction"] = {YEAR: True}
    data["benunits"]["b1"]["would_claim_council_tax_reduction"] = {YEAR: False}
    data["households"]["home"]["local_authority"] = {YEAR: authority}
    return data


def test_fact_schema_is_available():
    sim = Simulation(situation={"age": 40})
    for name in (INTEREST, DISREGARD):
        assert name in sim.tax_benefit_system.variables


@pytest.mark.parametrize(
    "interests,categories,expected",
    [
        ([F, F], [S, N], [False, True]),
        ([F, F], [N, S], [True, False]),
        ([F, F, F], [N, N, S], [True, True, False]),
        ([F, F], [M, N], [False, True]),
        ([F, F], [S, S], [True, True]),
        ([F, F], [M, M], [True, True]),
        ([F, F], [M, S], [True, True]),
        ([F, R], [S, N], [True, False]),
        ([F, R], [N, S], [True, False]),
        ([L, T], [S, N], [True, False]),
        ([C, T], [S, N], [False, True]),
        ([F, F], [S, U], [True, True]),
        ([F, F], [U, N], [True, True]),
    ],
)
def test_primary_group_and_qualified_disregards(interests, categories, expected):
    np.testing.assert_array_equal(
        flags(Simulation(situation=situation(interests, categories))), expected
    )


@pytest.mark.parametrize("tier", [F, L, T, C, R])
def test_equal_interest_classes_use_the_same_statutory_rule(tier):
    np.testing.assert_array_equal(
        flags(Simulation(situation=situation([tier, tier], [S, N]))),
        [False, True],
    )


@pytest.mark.parametrize("age,authority", [(25, "NEWHAM"), (72, "MERTON")])
def test_native_qualified_student_owner_has_no_ctr(age, authority):
    data = native_student_owner(age, authority)
    # No final-liability, applicable-income, eligibility or award overrides.
    forbidden = {
        LIABLE,
        "council_tax_reduction_applicable_income",
        "council_tax_reduction_scheme_supported",
        "council_tax_reduction_claimant_benunit",
        "council_tax_benefit",
        "simulated_council_tax_reduction_benunit",
    }
    assert not any(
        forbidden.intersection(values)
        for group in ("people", "benunits", "households")
        for values in data[group].values()
    )
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(flags(sim), [False, True])
    np.testing.assert_array_equal(
        sim.calculate("council_tax_reduction_claimant_benunit", YEAR), [False, True]
    )
    assert sim.calculate("council_tax_benefit", YEAR)[0] == 0
    assert sim.calculate("council_tax_reduction", YEAR)[0] == 0
    assert sim.calculate("council_tax_reduction_joint_liability_share", YEAR)[1] == 1


@pytest.mark.parametrize("interests", [[U, U], [F, U]])
def test_unknown_or_incomplete_interests_preserve_legacy(interests):
    data = situation(interests, [S, N])
    legacy = copy.deepcopy(data)
    for person in legacy["people"].values():
        person.pop(INTEREST)
        person.pop(DISREGARD)
    np.testing.assert_array_equal(
        flags(Simulation(situation=data)), flags(Simulation(situation=legacy))
    )


@pytest.mark.parametrize(
    "education",
    [
        {"in_HE": True},
        {"in_FE": True, "is_in_full_time_education": True},
        {"current_education": "TERTIARY", "is_in_full_time_education": True},
    ],
)
def test_education_alone_does_not_prove_a_discount_disregard(education):
    data = situation([F, F], [U, N])
    data["people"]["p0"].update(
        {key: {YEAR: value} for key, value in education.items()}
    )
    np.testing.assert_array_equal(flags(Simulation(situation=data)), [True, True])


def test_disability_receipt_alone_does_not_prove_smi_qualification():
    data = situation([F, F], [U, N])
    data["people"]["p0"]["pip_dl"] = {YEAR: 1000}
    np.testing.assert_array_equal(flags(Simulation(situation=data)), [True, True])


@pytest.mark.parametrize(
    "interests,categories,expected",
    [
        ([F, R], [S, N], [True, True]),
        ([F, R], [N, S], [True, False]),
        ([F, R], [N, M], [True, False]),
        ([F, R], [N, U], [True, True]),
        ([F, F], [S, N], [False, True]),
    ],
)
def test_section9_partner_boundary(interests, categories, expected):
    data = situation(interests, categories, groups=[[0, 1]])
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(
        sim.calculate("is_claimant_or_partner", YEAR), [True, True]
    )
    np.testing.assert_array_equal(flags(sim), expected)


def test_another_adult_in_the_family_is_not_automatically_the_owners_partner():
    data = situation([R, R, F], [N, N, N], ages=[40, 39, 30], groups=[[0, 1, 2]])
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(
        sim.calculate("is_claimant_or_partner", YEAR), [True, True, False]
    )
    np.testing.assert_array_equal(flags(sim), [False, False, True])


@pytest.mark.parametrize("age,expected", [(17, [True, False]), (18, [False, True])])
def test_residency_for_liability_starts_at_18(age, expected):
    np.testing.assert_array_equal(
        flags(Simulation(situation=situation([R, F], [N, N], ages=[40, age]))),
        expected,
    )


@pytest.mark.parametrize(
    "country", ["WALES", "SCOTLAND", "NORTHERN_IRELAND", "UNKNOWN"]
)
def test_other_countries_keep_their_legacy_liability(country):
    data = situation([F, F], [S, N], country=country)
    legacy = copy.deepcopy(data)
    for person in legacy["people"].values():
        person.pop(INTEREST)
        person.pop(DISREGARD)
    np.testing.assert_array_equal(
        flags(Simulation(situation=data)), flags(Simulation(situation=legacy))
    )


@pytest.mark.parametrize("year", [2015, 2025, 2026])
def test_english_rule_is_not_given_a_new_2026_commencement(year):
    sim = Simulation(situation=situation([F, F], [S, N], year=year))
    np.testing.assert_array_equal(sim.calculate(LIABLE, year), [False, True])


def test_annual_carry_future_facts_and_named_branch_isolation():
    parent = Simulation(situation=situation([F, F], [S, N]))
    np.testing.assert_array_equal(parent.calculate(LIABLE, 2027), [False, True])
    parent.set_input(DISREGARD, 2028, [N, N])
    np.testing.assert_array_equal(parent.calculate(LIABLE, 2027), [False, True])
    np.testing.assert_array_equal(parent.calculate(LIABLE, 2028), [True, True])
    child = parent.get_branch("ordinary_owners")
    child.set_input(DISREGARD, YEAR, [N, N])
    np.testing.assert_array_equal(flags(child), [True, True])
    np.testing.assert_array_equal(flags(parent), [False, True])
    np.testing.assert_array_equal(flags(parent.clone()), [False, True])


def test_public_input_frame_retains_verified_categories():
    frame = pd.DataFrame(
        {
            "person_id__2026": [101, 102],
            "person_benunit_id__2026": [201, 202],
            "person_household_id__2026": [301, 301],
            "benunit_id__2026": [201, 202],
            "household_id__2026": [301, 301],
            "age__2026": [40, 40],
            "is_household_head__2026": [True, False],
            "country__2026": ["ENGLAND", "ENGLAND"],
            INTEREST + "__2026": [F, F],
            DISREGARD + "__2026": [S, N],
        }
    )
    sim = Simulation(dataset=frame)
    np.testing.assert_array_equal(flags(sim), [False, True])
    again = Simulation(dataset=sim.to_input_dataframe())
    np.testing.assert_array_equal(flags(again), [False, True])


def test_mixed_household_vector_does_not_leak_a_disregard_between_homes():
    scenarios = [
        situation([F, F], [S, N]),
        situation([F, F], [S, S]),
        situation([F, F], [S, N], country="WALES"),
    ]
    combined = {"people": {}, "benunits": {}, "households": {}}
    for i, data in enumerate(scenarios):
        prefix = f"h{i}_"
        for group in combined:
            for name, values in data[group].items():
                values = copy.deepcopy(values)
                if "members" in values:
                    values["members"] = [
                        prefix + member for member in values["members"]
                    ]
                combined[group][prefix + name] = values
    np.testing.assert_array_equal(
        flags(Simulation(situation=combined)), [False, True, True, True, True, False]
    )


def test_explicit_final_liability_remains_an_authoritative_override():
    sim = Simulation(situation=situation([F, F], [S, N]))
    sim.set_input(LIABLE, YEAR, [True, True])
    np.testing.assert_array_equal(flags(sim), [True, True])

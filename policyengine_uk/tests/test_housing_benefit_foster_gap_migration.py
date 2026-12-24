"""Public migration warning, native awards and Core input-array precedence.

HB facts are assessed; these tests add no date arithmetic. Native cash anchors
come from the existing 2020 published-rate-backed foster-gap YAML fixtures.
"""

import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
YEAR = 2020
HB = "is_housing_benefit_approved_foster_parent_without_placement"
UC = "is_approved_foster_parent_without_placement"
NOTICE = "Housing Benefit foster-gap migration:"


def situation(legacy, explicit=None, ages=None, country="ENGLAND"):
    ages = ages or [40] * len(legacy)
    people = {}
    for i, value in enumerate(legacy):
        person = {"age": {YEAR: ages[i]}, "is_household_head": {YEAR: i == 0}}
        if value is not None:
            person[UC] = {YEAR: value}
        if explicit is not None and explicit[i] is not None:
            person[HB] = {YEAR: explicit[i]}
        people[f"p{i}"] = person
    people["p0"]["housing_benefit_reported"] = {YEAR: 1}
    return {
        "people": people,
        "benunits": {
            "b": {"members": list(people), "claims_universal_credit": {YEAR: False}}
        },
        "households": {
            "h": {
                "members": list(people),
                "country": {YEAR: country},
                "region": {
                    YEAR: "NORTHERN_IRELAND"
                    if country == "NORTHERN_IRELAND"
                    else "SOUTH_EAST"
                },
                "brma": {
                    YEAR: "BELFAST" if country == "NORTHERN_IRELAND" else "MAIDSTONE"
                },
                "rent": {YEAR: 10400},
                "tenure_type": {YEAR: "RENT_PRIVATELY"},
            }
        },
    }


def calculate_with_notices(sim, variable=HB, year=YEAR):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        result = sim.calculate(variable, year)
    notices = [w for w in caught if str(w.message).startswith(NOTICE)]
    assert all(issubclass(w.category, UserWarning) for w in notices)
    return result, notices


@pytest.mark.parametrize(
    "age,country,amount",
    [
        (30, "ENGLAND", 9753.12),
        (40, "ENGLAND", 9753.12),
        (70, "NORTHERN_IRELAND", 5536.96),
    ],
)
def test_legacy_only_default_warns_and_preserves_native_award(age, country, amount):
    legacy = Simulation(situation=situation([True], ages=[age], country=country))
    paid, notices = calculate_with_notices(legacy, "housing_benefit")
    assert notices
    assert paid[0] == pytest.approx(amount, abs=0.01)
    np.testing.assert_array_equal(legacy.calculate(HB, YEAR), [True])
    np.testing.assert_array_equal(legacy.calculate(UC, YEAR), [True])
    explicit = Simulation(situation=situation([True], [True], [age], country))
    paid, notices = calculate_with_notices(explicit, "housing_benefit")
    assert not notices
    assert paid[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("legacy", [False, None])
def test_negative_or_omitted_legacy_fact_has_no_migration_notice(legacy):
    values, notices = calculate_with_notices(Simulation(situation=situation([legacy])))
    np.testing.assert_array_equal(values, [False])
    assert not notices


@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize("age", [30, 40])
def test_explicit_hb_assessment_overrides_legacy_without_notice(explicit, age):
    sim = Simulation(situation=situation([True], [explicit], [age]))
    paid, notices = calculate_with_notices(sim, "housing_benefit")
    assert not notices
    expected = 9753.12 if explicit else (4620.20 if age == 30 else 7778.68)
    assert paid[0] == pytest.approx(expected, abs=0.01)
    np.testing.assert_array_equal(sim.calculate(HB, YEAR), [explicit])
    np.testing.assert_array_equal(sim.calculate(UC, YEAR), [True])
    assert sim.calculate("LHA_allowed_bedrooms", YEAR)[0] == 2


def test_legacy_default_keeps_each_person_in_a_mixed_array():
    sim = Simulation(situation=situation([True, False, True, False]))
    values, notices = calculate_with_notices(sim)
    np.testing.assert_array_equal(values, [True, False, True, False])
    assert notices


def test_complete_explicit_array_bypasses_fallback_for_every_person():
    sim = Simulation(
        situation=situation([True, True, True, True], [False, True, False, True])
    )
    values, notices = calculate_with_notices(sim)
    np.testing.assert_array_equal(values, [False, True, False, True])
    np.testing.assert_array_equal(sim.calculate(UC, YEAR), [True, True, True, True])
    assert not notices


@pytest.mark.parametrize("second", [False, True])
def test_partial_native_situation_uses_core_whole_array_precedence(second):
    # An explicit value for p1 creates the period's complete HB input array.
    # An omitted p0 cell is the ordinary False default, not a row-local fallback.
    sim = Simulation(situation=situation([True, True], [None, second]))
    values, notices = calculate_with_notices(sim)
    np.testing.assert_array_equal(values, [False, second])
    np.testing.assert_array_equal(sim.calculate(UC, YEAR), [True, True])
    assert not notices


def test_complete_public_dataset_array_keeps_both_assessments():
    frame = pd.DataFrame(
        {
            "person_id__2020": [101, 102],
            "person_benunit_id__2020": [201, 202],
            "person_household_id__2020": [301, 302],
            "benunit_id__2020": [201, 202],
            "household_id__2020": [301, 302],
            "age__2020": [40, 40],
            UC + "__2020": [True, False],
            HB + "__2020": [False, True],
        }
    )
    sim = Simulation(dataset=frame)
    values, notices = calculate_with_notices(sim)
    np.testing.assert_array_equal(values, [False, True])
    np.testing.assert_array_equal(sim.calculate(UC, YEAR), [True, False])
    assert not notices


def test_explicit_later_hb_facts_do_not_change_the_earlier_legacy_default():
    data = situation([True])
    data["people"]["p0"][HB] = {2021: False, 2022: True}
    sim = Simulation(situation=data)
    for year, expected in [(2021, False), (2022, True)]:
        values, notices = calculate_with_notices(sim, year=year)
        np.testing.assert_array_equal(values, [expected])
        assert not notices
    values, notices = calculate_with_notices(sim)
    np.testing.assert_array_equal(values, [True])
    assert notices


def test_future_legacy_fact_does_not_apply_to_an_earlier_period():
    data = situation([False])
    data["people"]["p0"][UC][2021] = True
    sim = Simulation(situation=data)
    values, notices = calculate_with_notices(sim)
    np.testing.assert_array_equal(values, [False])
    assert not notices
    values, notices = calculate_with_notices(sim, year=2021)
    np.testing.assert_array_equal(values, [True])
    assert notices


@pytest.mark.parametrize(
    "legacy,ages,expected",
    [
        ([False, True], [40, 39], True),
        ([False, False, True], [50, 49, 25], False),
    ],
)
def test_compatibility_keeps_claimant_partner_role_boundary(legacy, ages, expected):
    sim = Simulation(situation=situation(legacy, ages=ages))
    values, notices = calculate_with_notices(
        sim, "is_housing_benefit_qualifying_parent_or_carer"
    )
    np.testing.assert_array_equal(values, [expected])
    assert notices


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
def test_current_placement_still_qualifies_without_positive_legacy_notice(country):
    data = situation([False, False], ages=[30, 5], country=country)
    data["people"]["p1"]["is_looked_after_by_local_authority"] = {YEAR: True}
    sim = Simulation(situation=data)
    values, notices = calculate_with_notices(
        sim, "is_housing_benefit_qualifying_parent_or_carer"
    )
    np.testing.assert_array_equal(values, [True])
    assert not notices

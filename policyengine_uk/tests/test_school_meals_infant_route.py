"""Statutory school-lunch dates and independence from reported meal value.

Education Act 1996 s.512ZB(4C) defines the infant year groups by the majority
attaining ages 5, 6 and 7 during the school year. Children and Families Act
2014 s.106 introduced that route and s.512B(1)-(3); SI 2014/889 art.7(d)
commenced them on 1 September 2014. Section 512B(4)'s official amendment
annotation dates the CTC/arts-college counterpart to 29 June 2026.

Direct parameter checks preserve the mid-month college commencement without
inventing an infant college cohort. YAML cases separately exercise the monthly
flag. A paired-household check verifies the new eligibility observation has
no meal valuation or cash-income integration.
https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB
https://www.legislation.gov.uk/ukpga/1996/56/section/512B
https://www.legislation.gov.uk/ukpga/2014/6/section/106/enacted
https://www.legislation.gov.uk/uksi/2014/889/article/7
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation


@pytest.fixture(scope="module")
def infant_route_parameters():
    return CountryTaxBenefitSystem().parameters.gov.dfe.school_meals.infant_route


@pytest.mark.parametrize(
    "provider",
    [
        "MAINTAINED_SCHOOL",
        "PUPIL_REFERRAL_UNIT",
        "ACADEMY_SCHOOL",
        "ALTERNATIVE_PROVISION_ACADEMY",
    ],
)
@pytest.mark.parametrize(
    "day, expected",
    [
        ("2014-08-31", False),
        ("2014-09-01", True),
        ("2014-12-31", True),
        ("2015-01-01", True),
    ],
)
def test_infant_and_academy_provider_arms_begin_in_september_2014(
    infant_route_parameters, provider, day, expected
):
    """SI 2014/889 art.7(d) commences s.106 on 1 September, not a tax-year start."""
    assert getattr(infant_route_parameters.providers, provider)(day) == expected


@pytest.mark.parametrize(
    "provider",
    ["CITY_TECHNOLOGY_COLLEGE", "CITY_COLLEGE_FOR_TECHNOLOGY_OF_ARTS"],
)
@pytest.mark.parametrize(
    "day, expected",
    [
        ("2026-06-01", False),
        ("2026-06-28", False),
        ("2026-06-29", True),
        ("2026-07-01", True),
    ],
)
def test_college_provider_arms_preserve_the_actual_june_commencement(
    infant_route_parameters, provider, day, expected
):
    """Education Act s.512B(4) began on 29 June 2026, per its amendment note."""
    assert getattr(infant_route_parameters.providers, provider)(day) == expected


@pytest.mark.parametrize(
    "provider",
    [
        "MAINTAINED_NURSERY_SCHOOL",
        "SIXTEEN_TO_NINETEEN_ACADEMY",
        "OTHER",
        "UNKNOWN",
    ],
)
@pytest.mark.parametrize("day", ["2014-09-01", "2026-07-01"])
def test_other_provider_kinds_do_not_establish_this_statutory_component(
    infant_route_parameters, provider, day
):
    """Nursery extensions and other provider/contractual routes are out of scope."""
    assert not getattr(infant_route_parameters.providers, provider)(day)


@pytest.mark.parametrize("day", ["2014-09-01", "2026-07-01"])
def test_year_group_bounds_are_the_statutory_ages_attained_during_school_year(
    infant_route_parameters, day
):
    """Section 512ZB(4C) names majority ages 5, 6 and 7, rather than pupil age."""
    ages = infant_route_parameters.year_group_majority_age
    assert ages.minimum(day) == 5
    assert ages.maximum(day) == 7


def school_meals_household(requested):
    """One parent and a reception pupil with a fixed reported annual meal value."""
    return {
        "people": {
            "person1": {
                "age": {2026: 40},
                "employment_income": {2026: 30_000},
                "is_parent": {2026: True},
                "is_claimant_or_partner": {2026: True},
            },
            "person2": {
                "age": {2026: 4},
                "is_parent": {2026: False},
                "is_claimant_or_partner": {2026: False},
                # Observed survey amount, held equal in both situations.
                "free_school_meals": {2026: 480},
                "school_meals_registered_pupil": {"2026-07": True},
                "school_meals_provider_type": {"2026-07": "MAINTAINED_SCHOOL"},
                "school_meals_school_in_england": {"2026-07": True},
                "school_meals_year_group_majority_age": {"2026-07": 5},
                "school_meals_free_lunch_requested": {"2026-07": requested},
            },
        },
        "benunits": {"benunit": {"members": ["person1", "person2"]}},
        "households": {
            "household": {
                "members": ["person1", "person2"],
                "country": {2026: "ENGLAND"},
            }
        },
    }


def test_observed_eligibility_changes_without_changing_reported_value_or_income():
    """An eligibility observation creates no meal valuation or cash entitlement."""
    requested = Simulation(situation=school_meals_household(True))
    not_requested = Simulation(situation=school_meals_household(False))
    np.testing.assert_array_equal(
        requested.calculate("free_school_meals_infant_route_eligible", "2026-07"),
        [False, True],
    )
    np.testing.assert_array_equal(
        not_requested.calculate("free_school_meals_infant_route_eligible", "2026-07"),
        [False, False],
    )
    np.testing.assert_array_equal(
        requested.calculate("free_school_meals", 2026),
        not_requested.calculate("free_school_meals", 2026),
    )
    assert requested.calculate("free_school_meals", 2026)[1] == 480
    for variable in (
        "household_benefits",
        "household_tax",
        "household_net_income",
    ):
        np.testing.assert_array_equal(
            requested.calculate(variable, 2026),
            not_requested.calculate(variable, 2026),
            err_msg=f"School-lunch eligibility unexpectedly changes {variable}",
        )

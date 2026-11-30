from types import SimpleNamespace as Node

import numpy as np
from numpy.testing import assert_array_equal, assert_allclose
import pytest
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils.benefit_cap import benefit_cap_annual_limit
from policyengine_uk.utils.benefit_unit import has_sixteen_year_old_dependant
from policyengine_uk.utils.child_benefit import child_benefit_charge_share
from policyengine_uk.utils.class_2 import class_2_liable
from policyengine_uk.utils.employer_ni import (
    salary_sacrifice_cost_terms,
    secondary_class_1_threshold,
)


def test_benefit_cap_selects_the_four_annual_limits():
    # UC regulation 80A(2) and HB regulation 75CA(2), in force in April 2025.
    simulation = Simulation(
        situation={
            "people": {p: {"age": {"2025": 40}} for p in "abcd"},
            "benunits": {p: {"members": [p]} for p in "abcd"},
            "households": {
                p: {"members": [p], "region": {"2025": region}}
                for p, region in zip("abcd", ["LONDON", "NORTH_WEST"] * 2)
            },
        }
    )
    year = period("2025")
    # A formula call reads encoded enums from the population.
    simulation.tracer.record_calculation_start("benefit_cap_annual_limit", year)
    try:
        assert_allclose(
            benefit_cap_annual_limit(
                simulation.benunit,
                year,
                simulation.tax_benefit_system.parameters,
                np.array([True, True, False, False]),
            ),
            [16_967, 14_753, 25_323, 22_020],
        )
    finally:
        simulation.tracer.record_calculation_end()


def test_sixteen_year_old_dependant_excludes_claimants_and_other_ages():
    ages = [15, 16, 16.99, 17, 16]
    situation = {
        "people": {
            str(i): {"age": {"2025": age}, "is_claimant_or_partner": {"2025": i == 4}}
            for i, age in enumerate(ages)
        },
        "benunits": {str(i): {"members": [str(i)]} for i in range(len(ages))},
    }
    simulation = Simulation(situation=situation)
    assert_array_equal(
        has_sixteen_year_old_dependant(simulation.benunit, period("2025")),
        [False, True, True, False, False],
    )


@pytest.mark.parametrize(
    "start, stop, expected",
    [
        (60, 80, [0, 0, 0, 0.25, 1, 1]),
        (60, 60, [0, 0, 0, 1, 1, 1]),
        (60, 50, [0, 0, 0, 1, 1, 1]),
    ],
)
def test_child_benefit_share_bounds_the_taper_and_handles_a_cliff(
    start, stop, expected
):
    assert_allclose(
        child_benefit_charge_share([-1, 0, 60, 65, 80, 100], start, stop), expected
    )
    assert child_benefit_charge_share([], start, stop).size == 0


@pytest.mark.parametrize("year, threshold", [(2022, 11_908), (2023, 12_570)])
def test_class_2_requires_profits_to_exceed_the_lower_threshold(year, threshold):
    # Section 11(2) uses a strict comparison in both of these tax years.
    simulation = Simulation(situation={"people": {"adult": {"age": {str(year): 40}}}})
    schedule = simulation.tax_benefit_system.parameters(
        str(year)
    ).gov.hmrc.national_insurance.class_2
    assert_array_equal(
        class_2_liable(np.array([-1, 0, 6_725, threshold, threshold + 1]), schedule),
        [False, False, False, False, True],
    )


def test_older_class_2_schedule_includes_profits_at_the_small_threshold():
    schedule = Node(
        lower_profits_threshold_applies=False,
        lower_profits_threshold=0,
        small_profits_threshold=100,
    )
    assert_array_equal(
        class_2_liable(np.array([-1, 0, 99, 100, 101]), schedule),
        [False, False, False, True, True],
    )
    assert class_2_liable(np.array([]), schedule).size == 0


def test_employer_threshold_uses_the_higher_apprentice_or_under_21_limit():
    # Synthetic weekly thresholds make each of the three routes distinguishable.
    schedule = Node(
        thresholds=Node(
            upper_secondary_threshold=300, apprentice_upper_secondary_threshold=200
        ),
        secondary_zero_rate_age_limits=Node(under_21_group=21, relevant_apprentice=25),
        employer_scale=Node(components=[None, Node(threshold=100)]),
    )
    values = {
        "age": np.array([20, 20, 21, 21, 24, 25]),
        "is_apprentice": np.array([False, True, False, True, True, True]),
    }
    assert_array_equal(
        secondary_class_1_threshold(lambda name, _: values[name], "2025", schedule),
        [15_600, 15_600, 5_200, 10_400, 10_400, 5_200],
    )


def test_salary_sacrifice_separates_cash_pay_from_nic_only_earnings():
    values = {
        "salary_sacrifice_returned_to_income": np.array([500, 0, 20]),
        "salary_sacrifice_broad_base_haircut": np.array([50, 0, -20]),
        "salary_sacrifice_pension_ni_excess": np.array([100, 0, 30]),
    }
    pay, nic_only = salary_sacrifice_cost_terms(lambda name, _: values[name], "2025")
    assert_array_equal(pay, [550, 0, 0])
    assert_array_equal(nic_only, [100, 0, 30])

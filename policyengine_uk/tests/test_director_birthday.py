import numpy as np
import pytest

from policyengine_uk.utils import employer_ni


def test_ca44_november_2022_paragraphs_57_to_59():
    # Unequal payments in CA44 cannot be entered as twelve equal month ends.
    # The first £12,000 uses the secondary threshold. Charge the last £9,700.
    charged = employer_ni.director_chargeable_pay(21_700, 12_000, 9_100, 50_270)
    assert charged * 0.1453 == pytest.approx(1_409.41, abs=0.01)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_director_rate_reform_preserves_cost_across_bands():
    from policyengine_uk.tests.test_ni_full_year_director_years import (
        DIRECTOR_EMPLOYER_RATE,
        simulate,
    )

    # With six earlier payments, the chargeable amounts are zero, pay less
    # £9,100, half the pay, then pay less £50,270. Solve at 16% in each band.
    people = [
        {
            "age": 21,
            "date_of_birth": 20011006,
            "is_full_year_category_a_director": True,
            "employment_income": pay,
        }
        for pay in (8_000, 12_000, 30_000, 110_000)
    ]
    sim = simulate(people, 2022, {DIRECTOR_EMPLOYER_RATE: 0.16})
    costs = [8_000, 12_000 + 2_900 * 0.1453, 32_179.50, 110_000 + 59_730 * 0.1453]
    expected = [
        8_000,
        (costs[1] + 9_100 * 0.16) / 1.16,
        costs[2] / 1.08,
        (costs[3] + 50_270 * 0.16) / 1.16,
    ]
    assert sim.calculate("employment_income", 2022) == pytest.approx(expected, abs=0.01)
    assert sim.calculate("adjusted_employer_cost", 2022) == pytest.approx(
        costs, abs=0.01
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_a_higher_first_age_limit_covers_an_apprentice_turning_25():
    from policyengine_uk.tests.test_ni_full_year_director_years import simulate

    limit = (
        "gov.hmrc.national_insurance.class_1.secondary_zero_rate_age_limits."
        "under_21_group"
    )
    director = {
        "age": 25,
        "date_of_birth": 19971006,
        "is_full_year_category_a_director": True,
        "is_apprentice": True,
        "employment_income": 30_000,
    }
    # The employer pays £2,179.50 today and nothing if the limit is 30. The
    # cost stays the same, so pay rises by that amount.
    sim = simulate([director], 2022, {limit: 30})
    assert sim.calculate("ni_class_1_employer", 2022)[0] == 0
    assert sim.calculate("employment_income", 2022)[0] == pytest.approx(
        32_179.50, abs=0.01
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_equal_age_limits_use_the_higher_upper_limit():
    from policyengine_uk.tests.test_ni_full_year_director_years import simulate

    class_1 = "gov.hmrc.national_insurance.class_1"
    director = {
        "age": 24,
        "date_of_birth": 19980403,
        "is_full_year_category_a_director": True,
        "is_apprentice": True,
        "employment_income": 56_000,
    }
    # £1,153.85 a week is £60,000 a year, above all of the pay.
    reform = {
        f"{class_1}.secondary_zero_rate_age_limits.under_21_group": 25,
        f"{class_1}.thresholds.upper_secondary_threshold": 1_153.85,
    }
    sim = simulate([director], 2022, reform)
    assert sim.calculate("ni_class_1_employer", 2022)[0] == 0


def test_no_rate_leaves_the_cost_as_pay():
    bands = employer_ni._DirectorBands(
        [], np.array([True]), np.array([0.5]), 9_100, np.array([np.inf])
    )
    cost = np.array([32_179.50])
    assert bands.solve(cost, 0, 0).tolist() == cost.tolist()

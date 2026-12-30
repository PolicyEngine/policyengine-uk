"""Contracted-out earnings for separate jobs and part-year liability."""

import pytest

from policyengine_uk.tests.test_contracted_out_ni import simulation


@pytest.mark.parametrize(
    "name",
    [
        "ni_class_1_employee_primary",
        "ni_class_1_contracted_out_earnings",
        "is_in_contracted_out_pension_scheme",
    ],
)
def test_two_jobs_guidance(name):
    variable = simulation(8200).tax_benefit_system.variables[name]
    assert "two jobs" in (variable.documentation or "").lower()
    assert "combined qualifying earnings" in variable.documentation


@pytest.mark.parametrize(
    "pay, age, without_band, with_band",
    [
        # Without a payment entry, £3,237.65 less 12% of £136.
        (8200, 40, 3221.3300, 3441.5500),
    ],
)
def test_two_jobs_below_monthly_threshold(pay, age, without_band, with_band):
    sim = simulation(pay, age=age, profits=60_000)
    sim.set_input("ni_class_2", 2015, [0])
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(
        without_band, abs=0.001
    )
    # Only the first job exceeds the lower earnings limit, by £186 monthly.
    sim.set_input("ni_class_1_contracted_out_earnings", 2015, [12 * 186])
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(with_band, abs=0.001)


def test_director_with_six_liable_paydays_keeps_unmatched_payment():
    sim = simulation(30_000, age=65, director=True, profits=60_000)
    sim.set_input("date_of_birth", 2015, [19501006])
    sim.set_input("is_male", 2015, [True])
    # 12% of £6,940 less 1.4% of £9,176, rounded to pennies.
    sim.set_input("ni_class_1_employee_primary", 2015, [704.34])
    # Known fallback: six monthly shares of the entry and £72.80 Class 2.
    # Step Four = £2,812.68, plus 2% of (£51,940 - £2,812.68 / 9%).
    assert sim.calculate("ni_class_4", 2015)[0] == pytest.approx(3226.4400, abs=0.001)

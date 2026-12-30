"""A measurement keeps the contribution entered for the original pay."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.dynamics.progression import calculate_derivative
from policyengine_uk.tests.test_contracted_out_ni import simulation


def test_entered_primary_in_pay_step():
    payments = {30_000: 2_293.92, 33_360: 2_650.08, 8_400: 4.32}
    people = {
        str(pay): {
            "age": {2015: 35},
            "employment_income": {2015: pay},
            "self_employment_income": {2015: 60_000},
            "is_in_contracted_out_pension_scheme": {2015: True},
        }
        for pay in payments
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {p: {"members": [p]} for p in people},
            "households": {
                p: {"members": [p], "region": {2015: "LONDON"}} for p in people
            },
        }
    )
    sim.set_input("ni_class_1_employee_primary", 2015, list(payments.values()))
    # Regulation 100(4) restores the same main contribution in both runs.
    # Only higher-rate tax takes a share of the £1,000 step.
    np.testing.assert_allclose(
        sim.calculate("marginal_tax_rate", 2015), 0.4000, atol=1e-5
    )
    # Secondary NI rises by 13.8% less 3.4%. At £8,400 the held
    # £40.32 also leaves 1.4% of £3,568 less £40.32 unused.
    cost = np.array([1104, 1104, 1104 - (0.014 * 3568 - 40.32)])
    np.testing.assert_allclose(
        sim.calculate("marginal_tax_rate_wrt_employer_cost", 2015),
        1 - 600 / cost,
        atol=1e-5,
    )
    np.testing.assert_array_equal(
        calculate_derivative(sim, "ni_class_4", year=2015), 0.0000
    )
    # A real pay change invalidates the payment match. Step Four then
    # deducts the entered payment, not the original unreduced charge.
    sim.set_input("employment_income", 2015, np.array(list(payments)) + 1000)
    step = 3092.05 - np.array(list(payments.values()))
    np.testing.assert_allclose(
        sim.calculate("ni_class_4", 2015),
        step + 0.02 * (34325 - step / 0.09) + 352.30,
        atol=0.001,
    )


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
        # Six liable paydays. £3,237.65 less £72.80 Class 2 in Case 1.
        (8220, 65, 3441.5500, 3164.8500),
        # Step Four deducts 12% of £288 for a single job.
        (8352, 35, 3416.8478, 3441.5500),
        # Without a payment entry, £3,237.65 less 12% of £136.
        (8200, 40, 3221.3300, 3441.5500),
    ],
)
def test_two_jobs_below_monthly_threshold(pay, age, without_band, with_band):
    sim = simulation(pay, age=age, profits=60_000)
    if age == 65:
        sim.set_input("date_of_birth", 2015, [19501006])
        sim.set_input("is_male", 2015, [True])
    if pay == 8200:
        sim.set_input("ni_class_2", 2015, [0])
    else:
        sim.set_input("ni_class_1_employee_primary", 2015, [0])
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

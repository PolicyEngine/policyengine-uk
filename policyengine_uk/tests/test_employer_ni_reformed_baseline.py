"""Employer NI incidence where the baseline is itself a reform (#3252).

A simulation starts from its baseline's pay, so a pay response the baseline has
already made stays in the simulation's pay and in ``baseline_employer_cost``.

The person earns £80,000 in 2030 and has a £50,000 zero-emission company car. The
salary sacrifice cap's haircut of 0.16% leaves £79,872. Employer NI is 15% above
£5,000, and Class 1A is 15% of the car's benefit, 9% of its price (£4,500) under
current law and 10% (£5,000) after the 2030 company car tax rise. So the
employer's cost under current law is

    79,872 + 0.15 x (79,872 - 5,000) + 0.15 x 4,500 = £91,777.80

With full employee incidence, pay moves so that each reform keeps that cost.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2030
FROM_2030 = "2030-04-06.2100-12-31"
PAY = 79_872
COST = 91_777.80
THRESHOLD = 5_000


def employer_rate(rate):
    return {
        "gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {FROM_2030: rate}
    }


def incidence(share):
    return {
        "gov.contrib.policyengine.employer_ni.employee_incidence": {FROM_2030: share}
    }


def simulate(reform=None, baseline=None):
    simulation = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: 80_000},
                    "company_car_list_price": {YEAR: 50_000},
                    "company_car_co2_emissions": {YEAR: 0},
                }
            },
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        },
        reform=reform,
    )
    if baseline is not None:
        simulation.baseline = baseline
    return simulation


def value(simulation, variable):
    return float(np.asarray(simulation.calculate(variable, YEAR))[0])


def money(amount):
    return pytest.approx(amount, abs=0.02)


def pay_at(cost, rate, benefit):
    """Pay above the threshold at which the employer's cost is ``cost``."""
    return (cost - rate * benefit + rate * THRESHOLD) / (1 + rate)


CAR_RISE_PAY = pay_at(COST, 0.15, 5_000)
RATE_RISE_ON_CAR_RISE = {**COMPANY_CAR_TAX_RISE_2030, **employer_rate(0.16)}


def test_a_rate_rise_on_a_reformed_baseline():
    # The baseline's Class 1A rises by £75, and its pay falls by 75 / 1.15.
    # At 16% the Class 1A is £800, and pay is (91,777.80 - 800 + 800) / 1.16.
    car_rise = simulate(COMPANY_CAR_TAX_RISE_2030)
    simulation = simulate(RATE_RISE_ON_CAR_RISE, baseline=car_rise)
    assert value(car_rise, "employment_income") == money(79_806.78)
    assert value(car_rise, "employer_cost") == money(COST)
    assert value(simulation, "baseline_employer_cost") == money(COST)
    assert value(simulation, "employment_income") == money(79_118.79)
    assert value(simulation, "employer_ni_fixed_employer_cost_change") == money(
        79_118.79 - PAY
    )
    assert value(simulation, "adjusted_employer_cost") == money(COST)
    assert value(simulation, "employer_cost") == money(COST)


def test_the_steps_on_the_way_to_a_reform_do_not_change_its_pay():
    # Each step keeps the employer's cost, so pay depends on the last one only.
    car_rise = simulate(COMPANY_CAR_TAX_RISE_2030)
    middle = simulate(
        {**COMPANY_CAR_TAX_RISE_2030, **employer_rate(0.155)}, baseline=car_rise
    )
    for baseline in (None, car_rise, middle):
        simulation = simulate(RATE_RISE_ON_CAR_RISE, baseline=baseline)
        assert value(simulation, "baseline_employer_cost") == money(COST)
        assert value(simulation, "employment_income") == money(79_118.79)


def test_a_reform_with_the_baselines_charges_keeps_the_baselines_pay():
    # No charge differs from the baseline's, so nothing more happens to pay.
    car_rise = simulate(COMPANY_CAR_TAX_RISE_2030)
    simulation = simulate(COMPANY_CAR_TAX_RISE_2030, baseline=car_rise)
    assert value(simulation, "employment_income") == money(CAR_RISE_PAY)
    assert value(simulation, "employer_cost") == money(COST)
    assert value(simulation, "baseline_employer_cost") == money(COST)


def test_undoing_the_baselines_rate_rise_restores_current_law_pay():
    # At 16% pay is (91,777.80 - 720 + 800) / 1.16 = £79,187.76. Going back to
    # 15% at the same cost gives (91,777.80 - 675 + 750) / 1.15 = £79,872.
    rate_rise = simulate(employer_rate(0.16))
    simulation = simulate(employer_rate(0.15), baseline=rate_rise)
    assert value(rate_rise, "employment_income") == money(79_187.76)
    assert value(simulation, "employment_income") == money(PAY)
    assert value(simulation, "employer_cost") == money(COST)


@pytest.mark.parametrize("share", [0, 0.5])
def test_part_of_the_cost_falls_on_pay_from_the_baselines_pay(share):
    # The baseline responds in full. The rate rise then takes ``share`` of the
    # further fall that would keep the cost, starting from the baseline's pay.
    car_rise = simulate(COMPANY_CAR_TAX_RISE_2030)
    simulation = simulate(
        {**RATE_RISE_ON_CAR_RISE, **incidence(share)}, baseline=car_rise
    )
    pay = CAR_RISE_PAY + share * (pay_at(COST, 0.16, 5_000) - CAR_RISE_PAY)
    assert value(simulation, "employment_income") == money(pay)
    assert value(simulation, "baseline_employer_cost") == money(COST)
    # Pay, Class 1 at 16% and Class 1A of £800.
    assert value(simulation, "adjusted_employer_cost") == money(
        pay + 0.16 * (pay - THRESHOLD) + 800
    )


def test_a_baseline_that_does_not_respond_keeps_its_higher_cost():
    # With no employee incidence, the car tax rise leaves pay at £79,872 and
    # costs the employer £75 more. The rate rise then keeps £91,852.80.
    car_rise = simulate({**COMPANY_CAR_TAX_RISE_2030, **incidence(0)})
    simulation = simulate(RATE_RISE_ON_CAR_RISE, baseline=car_rise)
    assert value(car_rise, "employment_income") == money(PAY)
    assert value(simulation, "baseline_employer_cost") == money(91_852.80)
    assert value(simulation, "employment_income") == money(91_852.80 / 1.16)


def test_the_baseline_cost_follows_pay_supplied_to_the_baseline():
    # 70,000 + 0.15 x 65,000 = £79,750, and Class 1A of £675 or £750.
    simulation = simulate(COMPANY_CAR_TAX_RISE_2030)
    for each in (simulation, simulation.baseline):
        each.set_input("employment_income", YEAR, [70_000])
    assert value(simulation.baseline, "employer_cost") == money(80_425)
    assert value(simulation, "baseline_employer_cost") == money(80_425)
    assert value(simulation, "adjusted_employer_cost") == money(80_500)

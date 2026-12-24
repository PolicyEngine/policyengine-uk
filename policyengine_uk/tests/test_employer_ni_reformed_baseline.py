"""Employer NI incidence where the baseline is itself a reform (#3252).

A simulation starts from its baseline's pay, so a pay response the baseline has
already made stays in the simulation's pay and in ``baseline_employer_cost``.

Unless a test says otherwise, the person earns £80,000 in 2030 and has a £50,000
zero-emission company car. The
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


def income_elasticity(elasticity):
    return {
        "gov.simulation.labour_supply_responses.income_elasticity": {
            FROM_2030: elasticity
        }
    }


def simulate(reform=None, baseline=None, *, pay=80_000, price=50_000, trace=False):
    simulation = Simulation(
        situation={
            "people": {
                "person": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: pay},
                    "company_car_list_price": {YEAR: price},
                    "company_car_co2_emissions": {YEAR: 0},
                }
            },
            "benunits": {"benunit": {"members": ["person"]}},
            "households": {"household": {"members": ["person"]}},
        },
        reform=reform,
        trace=trace,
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


@pytest.mark.parametrize(
    "pay, baseline_rate, rate, share, expected",
    [
        # At 16% the baseline's £80,000 earner, with no car, loses £645.45:
        # 79,872 + 0.15 x 74,872 = 91,102.80, and (91,102.80 + 800) / 1.16 is
        # 79,226.55. Someone on £0 or £300 (£299.52 after the haircut) here has
        # less than that to lose, whichever way the formula returns.
        (0, 0.16, 0.16, 1, 0),
        (0, 0.16, 0.17, 0.5, 0),
        (0, 0.16, 0.17, 0, 0),
        (300, 0.16, 0.16, 1, 0),
        (300, 0.16, 0.17, 0.5, 0),
        (300, 0.16, 0.17, 0, 0),
        # £1,000 is £998.40 after the haircut, which covers the £645.45.
        (1_000, 0.16, 0.16, 1, 352.95),
        # At 14% the same earner gains £656.77. Someone with no pay does not.
        (0, 0.14, 0.14, 1, 0),
        (0, 0.14, 0.13, 1, 0),
    ],
)
def test_the_baselines_response_takes_no_more_than_this_simulations_pay(
    pay, baseline_rate, rate, share, expected
):
    baseline = simulate(employer_rate(baseline_rate), price=0)
    simulation = simulate(
        {**employer_rate(rate), **incidence(share)},
        baseline=baseline,
        pay=pay,
        price=0,
    )
    assert value(baseline, "employer_ni_fixed_employer_cost_change") == money(
        {0.16: -645.45, 0.14: 656.77}[baseline_rate]
    )
    assert value(simulation, "employment_income") == money(expected)
    # All of this is below the threshold, so the employer pays no NI on it.
    assert value(simulation, "employer_cost") == money(expected)


def test_the_baseline_cost_counts_no_pay_below_zero():
    # The 16% baseline takes £684.24 from its £80,000 earner with a car, more
    # than all of the £300 here. So the baseline cost is its Class 1A of £720,
    # and at 15% a Class 1A of £675 leaves £45 of that for pay.
    baseline = simulate(employer_rate(0.16))
    simulation = simulate(employer_rate(0.15), baseline=baseline, pay=300)
    assert value(simulation, "baseline_employer_cost") == money(720)
    assert value(simulation, "employment_income") == money(45)
    assert value(simulation, "employer_cost") == money(720)


def test_pay_that_the_baseline_cut_to_nil_can_rise_again():
    # £60 of pay is £59.90 after the haircut, so it cannot absorb the car tax
    # rise's £75. The baseline's pay stops at nil, and its cost rises to its
    # Class 1A of £750. Undoing the rise takes Class 1A back to £675 at that
    # cost, which leaves £75 of pay, not the £59.90 under current law.
    car_rise = simulate(COMPANY_CAR_TAX_RISE_2030, pay=60)
    simulation = simulate(employer_rate(0.15), baseline=car_rise, pay=60)
    assert value(car_rise.baseline, "employment_income") == money(59.90)
    assert value(car_rise, "employment_income") == money(0)
    assert value(car_rise, "employer_cost") == money(750)
    assert value(simulation, "employment_income") == money(75)
    assert value(simulation, "employer_cost") == money(750)
    assert value(simulation, "baseline_employer_cost") == money(750)


def test_a_labour_supply_response_on_a_reformed_baseline():
    # The response is this simulation's, so both costs include it and the
    # baseline's 15% on it. Pay then moves to keep that cost at 16%.
    car_rise = simulate(COMPANY_CAR_TAX_RISE_2030)
    simulation = simulate(
        {**RATE_RISE_ON_CAR_RISE, **income_elasticity(-0.1)}, baseline=car_rise
    )
    response = value(simulation, "employment_income_behavioral_response")
    assert response > 10
    cost = COST + 1.15 * response
    assert value(simulation, "baseline_employer_cost") == money(cost)
    assert value(simulation, "employment_income") == money(pay_at(cost, 0.16, 5_000))
    assert value(simulation, "employer_cost") == money(cost)


def test_a_labour_supply_response_of_the_baselines_own():
    # The baseline's response to employer NI is worked out at its pay after
    # its labour supply response, and is carried here. The labour supply
    # response is not. At 16%, each pound of it moves the pay response by
    # 1.15 / 1.16 - 1, or -0.86p.
    rate_rise = simulate({**employer_rate(0.16), **income_elasticity(-0.1)})
    simulation = simulate(employer_rate(0.16), baseline=rate_rise)
    response = value(rate_rise, "employment_income_behavioral_response")
    assert response > 10
    assert value(rate_rise, "employment_income") == money(
        pay_at(COST + 1.15 * response, 0.16, 4_500)
    )
    pay = pay_at(COST, 0.16, 4_500) + response * (1.15 / 1.16 - 1)
    assert value(simulation, "employment_income_behavioral_response") == 0
    assert value(simulation, "employment_income") == money(pay)
    # Pay, Class 1 at 16% and Class 1A of £720.
    assert value(simulation, "baseline_employer_cost") == money(
        pay + 0.16 * (pay - THRESHOLD) + 720
    )


@pytest.mark.parametrize("trace", [False, True], ids=["simple", "full"])
@pytest.mark.parametrize("elasticity", [0, -0.1])
def test_a_reformed_baseline_can_share_its_simulations_tracer(trace, elasticity):
    # The simulation, its baseline and that baseline's own baseline each work
    # out the same variable, one inside the other. On one tracer Core would
    # take that for a circle.
    def pair():
        baseline = simulate(
            {**COMPANY_CAR_TAX_RISE_2030, **income_elasticity(elasticity)},
            trace=trace,
        )
        return simulate(
            {**RATE_RISE_ON_CAR_RISE, **income_elasticity(elasticity)},
            baseline=baseline,
            trace=trace,
        )

    apart, together = pair(), pair()
    tracer = together.tracer
    simulations = (together, together.baseline, together.baseline.baseline)
    for simulation in simulations:
        simulation.tracer = tracer
    if elasticity == 0:
        assert value(together, "employment_income") == money(79_118.79)
    for variable in (
        "employment_income",
        "employer_ni_fixed_employer_cost_change",
        "baseline_employer_cost",
    ):
        assert value(together, variable) == value(apart, variable)
    # Each has the shared tracer back, with nothing left open on it.
    assert all(simulation.tracer is tracer for simulation in simulations)
    assert not tracer.stack


def test_a_baseline_given_other_inputs_keeps_its_response():
    # Neither simulation has a reform that changes a charge. A car given to
    # both after they were built adds £675 of Class 1A to the baseline, which
    # compares with the copy of itself made without the car. So its pay falls
    # by 675 / 1.15 = £586.96, and the simulation's pay is the same.
    simulation = simulate(employer_rate(0.15), price=0)
    for each in (simulation, simulation.baseline):
        each.set_input("company_car_list_price", YEAR, [50_000])
    assert value(simulation.baseline, "ni_class_1a") == money(675)
    assert value(simulation.baseline, "employment_income") == money(79_285.04)
    assert value(simulation, "employment_income") == money(79_285.04)
    # 79,872 + 0.15 x 74,872, the cost without the car.
    assert value(simulation, "baseline_employer_cost") == money(91_102.80)
    assert value(simulation, "employer_cost") == money(91_102.80)

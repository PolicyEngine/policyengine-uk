"""Class 1A changes enter the existing employer-NI incidence budget.

The assertions use the employer's piecewise cash budget, independently of the
incidence formulas. Class 1A itself is computed from real company-car inputs
(SSCBA 1992 s.10); neither that liability nor a wage response is supplied.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.scenarios import company_car_tax_rise_2030
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

INCIDENCE = "gov.contrib.policyengine.employer_ni"
EMPLOYER_RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def situation(year, pay, *, age=40, price=40_000, emissions=120):
    return {
        "people": {
            "person": {
                "age": {year: age},
                "employment_income": {year: pay},
                "company_car_list_price": {year: price},
                "company_car_co2_emissions": {year: emissions},
            }
        },
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }


def assert_cost_agreement(simulation, year):
    for world, replica in [
        (simulation.baseline, "baseline_employer_cost"),
        (simulation, "adjusted_employer_cost"),
    ]:
        # These fixtures have no statutory pay or employer pension. Checking
        # the independently assembled total prevents all cost replicas from
        # agreeing merely because they share the same omitted Class 1A.
        cash_and_ni = values(world, "employment_income", year) + values(
            world, "ni_employer", year
        )
        np.testing.assert_allclose(
            values(world, "employer_cost", year), cash_and_ni, atol=0.02, rtol=0
        )
        np.testing.assert_allclose(
            values(simulation, replica, year), cash_and_ni, atol=0.02, rtol=0
        )


@pytest.mark.parametrize("age", [40, 20])
def test_class_1a_rate_change_preserves_total_employer_cost(age):
    year, pay = 2026, 80_000 if age == 40 else 30_000
    simulation = Simulation(
        situation=situation(year, pay, age=age),
        reform={EMPLOYER_RATE: {"2026-04-06.2100-12-31": 0.16}},
    )
    baseline_parameters = simulation.baseline.tax_benefit_system.parameters(str(year))
    reform_parameters = simulation.tax_benefit_system.parameters(str(year))
    baseline_class_1 = baseline_parameters.gov.hmrc.national_insurance.class_1
    reform_class_1 = reform_parameters.gov.hmrc.national_insurance.class_1
    rb = baseline_class_1.employer_scale.components[1].rate
    rr = reform_class_1.employer_scale.components[1].rate
    tb = baseline_class_1.employer_scale.components[1].threshold * 52
    tr = reform_class_1.employer_scale.components[1].threshold * 52
    if age < 21:
        tb = max(tb, baseline_class_1.thresholds.upper_secondary_threshold * 52)
        tr = max(tr, reform_class_1.thresholds.upper_secondary_threshold * 52)

    # HMRC 480 Appendix 2: a 120g/km petrol car has a 30% benefit in
    # 2026-27, hence 40,000 * .30 = 12,000. The actual Class 1A follows
    # the secondary percentage (SSCBA 1992 s.10(5)).
    benefit = 12_000
    assert values(simulation, "benefits_in_kind", year) == pytest.approx([benefit])
    assert values(simulation.baseline, "ni_class_1a", year) == pytest.approx(
        [rb * benefit]
    )
    assert values(simulation, "ni_class_1a", year) == pytest.approx([rr * benefit])
    baseline_total = pay + rb * max(pay - tb, 0) + rb * benefit
    target = baseline_total - rr * benefit
    expected_pay = target if target <= tr else (target + rr * tr) / (1 + rr)
    assert expected_pay > 0
    assert values(simulation, "employment_income", year) == pytest.approx(
        [expected_pay], abs=0.02
    )
    assert values(simulation, "baseline_employer_cost", year) == pytest.approx(
        [baseline_total], abs=0.02
    )
    assert values(simulation, "adjusted_employer_cost", year) == pytest.approx(
        [baseline_total], abs=0.02
    )
    if age == 20:
        # Under-21 Class 1 zero-rating is not a Class 1A exemption.
        assert values(simulation, "ni_class_1_employer", year) == pytest.approx([0])
        assert expected_pay == pytest.approx(29_880, abs=0.02)
    assert_cost_agreement(simulation, year)


def test_company_car_scenario_changes_pay_without_a_class_1_schedule_change():
    year, initial_pay = 2030, 80_000
    simulation = Simulation(
        situation=situation(year, initial_pay, price=50_000, emissions=0),
        scenario=company_car_tax_rise_2030,
    )
    baseline_parameters = simulation.baseline.tax_benefit_system.parameters(str(year))
    reform_parameters = simulation.tax_benefit_system.parameters(str(year))
    baseline_class_1 = baseline_parameters.gov.hmrc.national_insurance.class_1
    reform_class_1 = reform_parameters.gov.hmrc.national_insurance.class_1
    r = baseline_class_1.employer_scale.components[1].rate
    assert reform_class_1.employer_scale.components[1].rate == r
    assert (
        reform_class_1.employer_scale.components[1].threshold
        == baseline_class_1.employer_scale.components[1].threshold
    )
    assert (
        reform_parameters.gov.contrib.policyengine.employer_ni.employee_incidence == 1
    )
    haircut = baseline_parameters.gov.contrib.behavioral_responses.salary_sacrifice_broad_base_haircut_rate
    expected_opening_pay = initial_pay * (1 - haircut)
    assert values(simulation.baseline, "employment_income", year) == pytest.approx(
        [expected_opening_pay], abs=0.02
    )
    # The existing scenario moves the zero-emission percentage from 9 to
    # 10 points, without a new NI parameter: benefit 4,500 -> 5,000.
    assert values(simulation.baseline, "benefits_in_kind", year) == pytest.approx(
        [4_500]
    )
    assert values(simulation, "benefits_in_kind", year) == pytest.approx([5_000])
    class_1a_change = values(simulation, "ni_class_1a", year) - values(
        simulation.baseline, "ni_class_1a", year
    )
    assert class_1a_change == pytest.approx([r * 500])
    expected_change = -r * 500 / (1 + r)
    assert values(simulation, "employer_ni_fixed_employer_cost_change", year) == (
        pytest.approx([expected_change], abs=0.02)
    )
    assert values(simulation, "employment_income", year) == pytest.approx(
        [expected_opening_pay + expected_change], abs=0.02
    )
    assert_cost_agreement(simulation, year)
    np.testing.assert_allclose(
        values(simulation, "adjusted_employer_cost", year),
        values(simulation, "baseline_employer_cost", year),
        atol=0.02,
        rtol=0,
    )


def test_another_persons_company_car_leaves_a_response_unchanged():
    # The reform raises the zero-emission percentage and the salary sacrifice
    # cap. With no company car, the second person's own employer NI schedule
    # and Class 1A stay the same, so their pay does not respond, as it would
    # not if they were the only person in the simulation. Their sacrifice above
    # the 2,000 cap stops bearing employer NI (15% of 3,000 = 450). The model
    # assumes that employers spread the cap's cost over everyone's pay
    # (salary_sacrifice_broad_base_haircut), so it isn't returned to them.
    year = 2030
    case = situation(year, 80_000, price=50_000, emissions=0)
    case["people"]["no_car"] = {
        "age": {year: 40},
        "employment_income": {year: 60_000},
        "pension_contributions_via_salary_sacrifice": {year: 5_000},
    }
    case["benunits"]["benunit"]["members"].append("no_car")
    case["households"]["household"]["members"].append("no_car")
    simulation = Simulation(
        situation=case,
        reform={
            **COMPANY_CAR_TAX_RISE_2030,
            "gov.hmrc.national_insurance.salary_sacrifice_pension_cap": {
                "2030-04-06.2100-12-31": 10_000
            },
        },
    )
    np.testing.assert_array_equal(
        values(simulation.baseline, "salary_sacrifice_pension_ni_excess", year),
        [0, 3_000],
    )
    np.testing.assert_array_equal(
        values(simulation, "salary_sacrifice_pension_ni_excess", year), [0, 0]
    )
    change = values(simulation, "employer_ni_fixed_employer_cost_change", year)
    # The driver's Class 1A rises by 15% of 500 = 75, and 75 / 1.15 = 65.22.
    assert change[0] == pytest.approx(-65.22, abs=0.02)
    assert change[1] == 0


def weighted_car_simulation(employee, consumer, capital):
    # One person in household 1, two in household 2. Neither exposures nor
    # person weights are uniform, and the third person has no company car.
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 2, 2],
                "person_household_id": [1, 2, 2],
                "age": [40, 40, 45],
                "employment_income": [80_000, 60_000, 70_000],
                "company_car_list_price": [50_000, 100_000, 0],
                "company_car_co2_emissions": [0, 0, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [2, 3],
                "region": ["LONDON", "WALES"],
                "council_tax": [0, 0],
                "tenure_type": ["OWNED_OUTRIGHT", "OWNED_OUTRIGHT"],
                "rent": [0, 0],
                "corporate_wealth": [10_000, 60_000],
                "food_and_non_alcoholic_beverages_consumption": [3_000, 8_000],
            }
        ),
        fiscal_year=2030,
    )
    return Simulation(
        dataset=dataset,
        reform={
            **COMPANY_CAR_TAX_RISE_2030,
            **{
                f"{INCIDENCE}.{name}_incidence": {"2030-04-06.2100-12-31": share}
                for name, share in [
                    ("employee", employee),
                    ("consumer", consumer),
                    ("capital", capital),
                ]
            },
        },
    )


def test_partial_incidence_allocates_the_weighted_class_1a_residual():
    simulation = weighted_car_simulation(employee=0.5, consumer=0.2, capital=0.6)
    year = 2030
    r = (
        simulation.tax_benefit_system.parameters(str(year))
        .gov.hmrc.national_insurance.class_1.employer_scale.components[1]
        .rate
    )
    delta_a = r * np.asarray([500, 1_000, 0])
    np.testing.assert_allclose(
        values(simulation, "ni_class_1a", year)
        - values(simulation.baseline, "ni_class_1a", year),
        delta_a,
        atol=0.01,
        rtol=0,
    )
    # With an unchanged above-threshold schedule, the full wage response
    # is -delta_a/(1+r). Half incidence leaves exactly half delta_a in costs.
    np.testing.assert_allclose(
        values(simulation, "employment_income", year)
        - values(simulation.baseline, "employment_income", year),
        -0.5 * delta_a / (1 + r),
        atol=0.02,
        rtol=0,
    )
    assert_cost_agreement(simulation, year)
    residual = values(simulation, "adjusted_employer_cost", year) - values(
        simulation, "baseline_employer_cost", year
    )
    np.testing.assert_allclose(residual, 0.5 * delta_a, atol=0.02, rtol=0)
    weights = values(simulation, "person_weight", year)
    np.testing.assert_array_equal(weights, [2, 3, 3])
    total = np.dot(weights, residual)
    assert total > 0
    consumer = values(simulation, "employer_ni_response_consumer_incidence", year)
    capital = values(simulation, "employer_ni_response_capital_incidence", year)
    # Household exposures are divided by membership, then normalised using
    # person weights: consumption [3000,4000,4000], wealth [10000,30000,30000].
    np.testing.assert_allclose(
        consumer,
        0.2 * total * np.asarray([3_000, 4_000, 4_000]) / 30_000,
        atol=0.01,
        rtol=0,
    )
    np.testing.assert_allclose(
        capital,
        0.6 * total * np.asarray([10_000, 30_000, 30_000]) / 200_000,
        atol=0.01,
        rtol=0,
    )
    assert np.dot(weights, consumer) == pytest.approx(0.2 * total, abs=0.02)
    assert np.dot(weights, capital) == pytest.approx(0.6 * total, abs=0.02)
    # Declared shares sum to .8, so .2 remains unallocated; do not renormalise.
    assert np.dot(weights, consumer + capital) == pytest.approx(0.8 * total, abs=0.02)


def test_all_three_zero_shares_preserve_static_scoring_with_real_exposures():
    simulation = weighted_car_simulation(employee=0, consumer=0, capital=0)
    year = 2030
    np.testing.assert_allclose(
        values(simulation, "employment_income", year),
        values(simulation.baseline, "employment_income", year),
        atol=0.01,
        rtol=0,
    )
    for variable in [
        "employer_ni_fixed_employer_cost_change",
        "employer_ni_response_consumer_incidence",
        "employer_ni_response_capital_incidence",
    ]:
        np.testing.assert_allclose(
            values(simulation, variable, year), 0, atol=0, rtol=0
        )
    delta_a = values(simulation, "ni_class_1a", year) - values(
        simulation.baseline, "ni_class_1a", year
    )
    assert delta_a[:2].min() > 0
    assert_cost_agreement(simulation, year)
    np.testing.assert_allclose(
        values(simulation, "adjusted_employer_cost", year)
        - values(simulation, "baseline_employer_cost", year),
        delta_a,
        atol=0.02,
        rtol=0,
    )


@pytest.mark.parametrize("pay", [0, 1])
def test_class_1a_change_preserves_zero_pay_and_the_cash_pay_floor(pay):
    simulation = Simulation(
        situation=situation(2030, pay, price=50_000, emissions=0),
        scenario=company_car_tax_rise_2030,
    )
    # A £75 Class 1A increase cannot be absorbed in zero or £1 of cash pay.
    # Allow a penny for float32 currency cancellation at the cash-pay floor.
    assert values(simulation, "employment_income", 2030) == pytest.approx([0], abs=0.01)
    assert_cost_agreement(simulation, 2030)
    assert (
        values(simulation, "adjusted_employer_cost", 2030)[0]
        > values(simulation, "baseline_employer_cost", 2030)[0]
    )


def test_another_persons_threshold_leaves_a_response_unchanged():
    # The reform raises the salary sacrifice cap and the under-21 threshold. The
    # adult's own rate, threshold and Class 1A stay the same, so their response
    # is the same alone as beside an unrelated 20-year-old.
    year = 2030
    reform = {
        "gov.hmrc.national_insurance.salary_sacrifice_pension_cap": {
            "2030-04-06.2100-12-31": 10_000
        },
        "gov.hmrc.national_insurance.class_1.thresholds.upper_secondary_threshold": {
            "2030-04-06.2100-12-31": 1_000
        },
    }
    adult = {
        "age": {year: 40},
        "employment_income": {year: 60_000},
        "pension_contributions_via_salary_sacrifice": {year: 5_000},
    }
    young = {"age": {year: 20}, "employment_income": {year: 30_000}}
    changes = []
    for people in ({"adult": adult}, {"adult": adult, "young": young}):
        simulation = Simulation(
            situation={
                "people": people,
                "benunits": {f"{name}_unit": {"members": [name]} for name in people},
                "households": {f"{name}_home": {"members": [name]} for name in people},
            },
            reform=reform,
        )
        change = values(simulation, "employer_ni_fixed_employer_cost_change", year)
        changes.append(change[0])
    assert changes == [0, 0]


def test_an_earner_under_16_bears_class_1a_without_class_1():
    # SSCBA 1992 s. 6(1)(b): no secondary Class 1 on an earner under 16. The
    # £50,000 car's benefit rises by £500, and 15% of that is £75. No Class 1
    # is saved as pay falls, so pay falls by the whole £75.
    simulation = Simulation(
        situation=situation(2030, 60_000, age=15, price=50_000, emissions=0),
        scenario=company_car_tax_rise_2030,
    )
    assert values(simulation, "ni_class_1_employer", 2030) == pytest.approx([0])
    assert values(
        simulation, "employer_ni_fixed_employer_cost_change", 2030
    ) == pytest.approx([-75], abs=0.02)
    assert_cost_agreement(simulation, 2030)
    np.testing.assert_allclose(
        values(simulation, "adjusted_employer_cost", 2030),
        values(simulation, "baseline_employer_cost", 2030),
        atol=0.02,
        rtol=0,
    )


def test_an_employer_rate_change_leaves_pay_under_16_alone():
    simulation = Simulation(
        situation=situation(2026, 60_000, age=15, price=0, emissions=0),
        reform={EMPLOYER_RATE: {"2026-04-06.2100-12-31": 0.16}},
    )
    assert values(simulation, "employer_ni_fixed_employer_cost_change", 2026) == [0]
    assert_cost_agreement(simulation, 2026)


def secondary_liability_reform(is_liable):
    """A reform of who an employer pays secondary Class 1 on, by age."""

    class ni_class_1_secondary_liable(Variable):
        entity = Person
        definition_period = YEAR
        value_type = bool
        label = "age-liable for secondary Class 1 NI"

        def formula(person, period, parameters):
            return is_liable(person("age", period))

    class reform(Reform):
        def apply(self):
            self.update_variable(ni_class_1_secondary_liable)

    return reform


EXEMPT_FROM_65 = secondary_liability_reform(lambda age: (age >= 16) & (age < 65))
LIABLE_AT_ANY_AGE = secondary_liability_reform(lambda age: age >= 0)


@pytest.mark.parametrize(
    "age, price, reform, baseline_cost, expected_change",
    [
        # Current law, on pay of 60,000 x (1 - 0.0016) = 59,904: Class 1 is
        # 15% x (59,904 - 5,000) = 8,235.60, and Class 1A on a £50,000 car's
        # £4,500 benefit is £675. The reform takes away the first and raises the
        # second by £75, so pay rises by 8,235.60 - 75.
        (68, 50_000, (EXEMPT_FROM_65, COMPANY_CAR_TAX_RISE_2030), 68_814.60, 8_160.60),
        # The exemption alone, with the car and without it.
        (68, 50_000, EXEMPT_FROM_65, 68_814.60, 8_235.60),
        (68, 0, EXEMPT_FROM_65, 68_139.60, 8_235.60),
        # A 40-year-old is liable either way.
        (40, 50_000, EXEMPT_FROM_65, 68_814.60, 0),
        # The other way round: the reform makes a 15-year-old liable. An earner
        # under 21 has a zero rate up to £50,270 (s. 9A). Pay of x costs
        # x + 15% x (x - 50,270) = 59,904, so x is 67,444.50 / 1.15 = 58,647.39.
        (15, 0, LIABLE_AT_ANY_AGE, 59_904, -1_256.61),
        # With a car whose Class 1A rises by £75 from £675:
        # (60,579 - 750 + 7,540.50) / 1.15 is 58,582.17.
        (
            15,
            50_000,
            (LIABLE_AT_ANY_AGE, COMPANY_CAR_TAX_RISE_2030),
            60_579,
            -1_321.83,
        ),
    ],
)
def test_a_reform_of_who_is_liable_for_class_1_changes_pay(
    age, price, reform, baseline_cost, expected_change
):
    simulation = Simulation(
        situation=situation(2030, 60_000, age=age, price=price, emissions=0),
        reform=reform,
    )
    assert values(simulation, "baseline_employer_cost", 2030) == pytest.approx(
        [baseline_cost], abs=0.02
    )
    assert values(
        simulation, "employer_ni_fixed_employer_cost_change", 2030
    ) == pytest.approx([expected_change], abs=0.02)
    # Full incidence: the reform's own employer cost is the baseline's.
    assert values(simulation, "employer_cost", 2030) == pytest.approx(
        [baseline_cost], abs=0.02
    )
    assert_cost_agreement(simulation, 2030)


def test_the_baseline_cost_includes_the_reforms_labour_supply_response():
    # The comparison holds earnings other than the employer NI response the same
    # on both sides, so the rebuilt cost is current law's own cost plus the
    # labour supply response and the 15% employer NI on it.
    simulation = Simulation(
        situation=situation(2030, 60_000, price=50_000, emissions=0),
        reform={
            **COMPANY_CAR_TAX_RISE_2030,
            "gov.simulation.labour_supply_responses.income_elasticity": {
                "2030-04-06.2100-12-31": -0.1
            },
        },
    )
    response = values(simulation, "employment_income_behavioral_response", 2030)
    assert response[0] > 1
    current_law_cost = values(simulation.baseline, "employer_cost", 2030)
    assert current_law_cost == pytest.approx([68_814.60], abs=0.02)
    for cost in ("baseline_employer_cost", "adjusted_employer_cost"):
        assert values(simulation, cost, 2030) == pytest.approx(
            current_law_cost + 1.15 * response, abs=0.02
        )

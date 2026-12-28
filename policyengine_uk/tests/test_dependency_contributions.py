"""calculate_dependency_contributions: the mean change in a target from zeroing
each variable it reads directly, with the others held."""

import numpy as np
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.tests.test_housing_benefit_accommodation_dates import (
    situation as housing_benefit_situation,
)
from policyengine_uk.tests.test_state_pension_components import (
    situation as state_pension_situation,
)
from policyengine_uk.utils.dependencies import (
    calculate_dependency_contribution_change,
    calculate_dependency_contributions,
    create_waterfall_chart,
    get_variable_dependencies,
)

YEAR = 2026


def family(earnings=80_000.0, pension=0.0, year=YEAR):
    people = {
        "adult": {
            "age": {year: 40},
            "employment_income": {year: earnings},
            "personal_pension_contributions": {year: pension},
        },
        "child": {"age": {year: 3}},
    }
    members = {"members": list(people)}
    return {
        "people": people,
        "benunits": {"benunit": members},
        "households": {"household": members},
    }


def stored(sim):
    values = {
        (name, branch, str(period)): np.array(
            sim.get_holder(name).get_array(period, branch)
        )
        for name in sim.tax_benefit_system.variables
        for branch, period in sim.get_holder(name).get_known_branch_periods()
    }
    return values, set(sim._user_input_keys or ()), set(sim.branches)


def contributions_leaving(sim, target, year=YEAR, **options):
    sim.calculate(target, year)
    values, inputs, branches = stored(sim)
    result = calculate_dependency_contributions(sim, target, year, **options)
    after, inputs_after, branches_after = stored(sim)
    assert after.keys() == values.keys()
    assert all(np.array_equal(after[key], values[key]) for key in values)
    assert (inputs_after, branches_after) == (inputs, branches)
    return result


def test_an_employee_on_30000():
    # 8% of earnings above £12,570: (30,000 - 12,570) x 8% = £1,394.40.
    sim = Simulation(situation=family(30_000.0), trace=True)
    result = contributions_leaving(sim, "ni_employee")
    assert result["ni_class_1_employee"] == pytest.approx(697.20, abs=0.01)
    result = contributions_leaving(sim, "ni_employee", map_to="household")
    assert result["ni_class_1_employee"] == pytest.approx(1_394.40, abs=0.01)
    result = contributions_leaving(sim, "ni_employee", filter=np.array([True, False]))
    assert result["ni_class_1_employee"] == pytest.approx(1_394.40, abs=0.01)


@pytest.mark.parametrize(
    "target",
    [
        "household_net_income",
        "ni_employee",
        "ni_class_1_employee",
        "child_benefit_entitlement",
    ],
)
def test_contributions_to_a_sum_add_up(target):
    sim = Simulation(situation=family(pension=10_000.0), trace=True)
    result = contributions_leaving(sim, target)
    mean = sim.calculate(target, YEAR).mean()
    assert mean > 0
    assert result.sum() == pytest.approx(mean, rel=1e-5)


def test_others_are_held():
    # Pension contributions lower household_tax, which is held here.
    sim = Simulation(situation=family(pension=10_000.0), trace=True)
    result = contributions_leaving(sim, "household_net_income")
    assert result["pension_contributions"] == pytest.approx(-10_000, abs=0.01)


def test_a_monthly_target_reads_what_its_months_read():
    expected = [
        "ni_class_1_employee_additional",
        "ni_class_1_employee_primary",
        "ni_class_1_primary_liable",
    ]
    sim = Simulation(situation=family(), trace=True)
    sim.calculate("ni_class_1_employee", YEAR)
    assert sorted(get_variable_dependencies("ni_class_1_employee", sim)) == expected
    assert sorted(sim.get_variable_dependencies("ni_class_1_employee")) == expected


def test_a_weighted_mean():
    people = {
        "low": {"age": {YEAR: 30}, "employment_income": {YEAR: 20_000.0}},
        "high": {"age": {YEAR: 45}, "employment_income": {YEAR: 90_000.0}},
    }
    situation = {
        "people": people,
        "benunits": {name: {"members": [name]} for name in people},
        "households": {
            "low": {"members": ["low"], "household_weight": {YEAR: 1.0}},
            "high": {"members": ["high"], "household_weight": {YEAR: 3.0}},
        },
    }
    sim = Microsimulation(situation=situation, trace=True)
    ni = sim.calculate("ni_employee", YEAR).values
    for options in ({}, {"map_to": "household"}):
        result = contributions_leaving(sim, "ni_employee", **options)
        assert result["ni_class_1_employee"] == pytest.approx(
            (ni[0] + 3 * ni[1]) / 4, rel=1e-5
        )


def test_a_calculated_value_stays_calculated():
    # housing_benefit_entitlement asks whether this income was supplied. The
    # zero must not count as supplied, or the award would rise to the full rent.
    sim = Simulation(situation=housing_benefit_situation((YEAR,)), trace=True)
    result = contributions_leaving(sim, "housing_benefit_entitlement")
    assert result["housing_benefit_applicable_income"] == 0


def test_a_supplied_state_pension_split():
    situation = state_pension_situation(70, "BASIC", 100, 2024)
    situation["people"]["person"].update(
        {
            "state_pension_flat_share": {2024: 0},
            "state_pension_addon_weekly_base": {2024: 100},
            "state_pension_split_type": {2024: "BASIC"},
        }
    )
    sim = Simulation(situation=situation, trace=True)
    assert contributions_leaving(sim, "additional_state_pension", 2024)[
        "state_pension_reported_excluding_age_addition"
    ] == pytest.approx(5_200)
    assert (
        contributions_leaving(sim, "overlapping_state_pension", 2024)[
            "basic_state_pension"
        ]
        == 0
    )


def test_what_cannot_be_measured_raises():
    # marginal_tax_rate sets higher earnings itself, in place of the zero.
    sim = Simulation(situation=family(30_000.0), trace=True)
    with pytest.raises(ValueError, match="can't be zero"):
        calculate_dependency_contributions(sim, "marginal_tax_rate", YEAR)
    # A target set as an input reads nothing.
    sim.set_input("household_net_income", YEAR, [1_234.0])
    with pytest.raises(ValueError, match="does not give the values"):
        calculate_dependency_contributions(sim, "household_net_income", YEAR)


def test_the_chart_and_the_change_table():
    baseline = Simulation(situation=family(), trace=True)
    reform = {
        "gov.hmrc.national_insurance.class_1.rates.employee.main": {
            "2026-01-01.2100-12-31": 0.12
        }
    }
    reformed = Simulation(situation=family(), reform=reform, trace=True)
    change = calculate_dependency_contribution_change(
        baseline, reformed, "ni_employee", YEAR
    )
    expected = [
        sim.calculate("ni_employee", YEAR).mean() for sim in (baseline, reformed)
    ]
    assert change.loc["ni_class_1_employee", "change"] == pytest.approx(
        expected[1] - expected[0], abs=0.01
    )
    chart = create_waterfall_chart(baseline, "ni_employee", YEAR)
    assert list(chart.data[0].x) == ["ni_class_1_employee"]


def test_zz_labour_supply_response():
    from policyengine_uk.model_api import Scenario

    scenario = Scenario(
        parameter_changes={
            "gov.hmrc.income_tax.rates.uk[0].rate": {2025: 0.30},
            "gov.simulation.labour_supply_responses.income_elasticity": {2025: -0.05},
            "gov.simulation.labour_supply_responses.substitution_elasticity": {
                2025: 0.25
            },
            "gov.simulation.capital_gains_responses.elasticity": {2025: 0},
            "gov.simulation.capital_gains_responses.mtr_elasticity": {2025: 0},
        }
    )
    sim = Simulation(
        situation=family(40_000.0, year=2025), scenario=scenario, trace=True
    )
    target = "employment_income_behavioral_response"
    response = sim.calculate(target, 2025).mean()
    assert response != 0
    result = contributions_leaving(sim, target, 2025)
    for term in ["income_elasticity_lsr", "substitution_elasticity_lsr"]:
        assert result[term] == pytest.approx(sim.calculate(term, 2025).mean(), rel=1e-4)


def test_zz_on_a_branch_and_twice():
    sim = Simulation(situation=family(), trace=True)
    branch = sim.get_branch("reform")
    first = contributions_leaving(branch, "ni_employee")
    assert first.equals(contributions_leaving(branch, "ni_employee"))
    assert first.equals(contributions_leaving(sim, "ni_employee"))


def test_zz_an_untraced_simulation():
    sim = Simulation(situation=family())
    assert contributions_leaving(sim, "ni_employee")["ni_class_1_employee"] > 0

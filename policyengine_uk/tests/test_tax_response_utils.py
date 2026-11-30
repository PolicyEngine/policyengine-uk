from types import SimpleNamespace as Node

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
import pytest
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import period

from policyengine_uk import Simulation
from policyengine_uk.utils import capital_gains as cgt
from policyengine_uk.utils.income_tax import net_income_from_adjusted_net_income
from policyengine_uk.utils.income_tax_allocation import (
    allocate_deductions,
    non_savings_deductions,
    share_meets_marriage_allowance_rate_test,
)
from policyengine_uk.utils.labour_supply_responses import (
    measurement_branches,
    response_source,
)


def test_badr_gains_are_between_zero_and_total_gains():
    values = {
        "capital_gains_before_response": np.array([-1, 0, 20, 20, 3_000_000]),
        "capital_gains_badr": np.array([3, 4, -1, 50, 2_000_000]),
    }
    assert_array_equal(
        cgt.badr_gains_before_response(lambda name, _: values[name], "2025"),
        [0, 0, 0, 20, 2_000_000],
    )
    assert cgt.badr_gains_before_response(lambda *_: np.array([]), "2025").size == 0


def test_assumption_exports_an_independent_serialisable_mapping():
    assumption = cgt.CapitalGainsResponseAssumption(
        period="2025",
        convention="mtr",
        elasticity=0,
        badr_elasticity=0,
        mtr_elasticity=-0.7,
        separate_badr_elasticity=False,
        sources={"mtr_elasticity": "override"},
        mtr_auto_resolved=True,
        warnings=("Example warning",),
    )
    exported = assumption.to_dict()
    assert exported == {
        "period": "2025",
        "convention": "mtr",
        "elasticity": 0,
        "badr_elasticity": 0,
        "mtr_elasticity": -0.7,
        "separate_badr_elasticity": False,
        "sources": {"mtr_elasticity": "override"},
        "mtr_auto_resolved": True,
        "warnings": ["Example warning"],
    }
    exported["sources"].clear()
    assert assumption.sources == {"mtr_elasticity": "override"}


def test_response_settings_zero_default_retention_only_under_the_mtr_convention():
    current = dict(
        elasticity=1,
        mtr_elasticity=0,
        separate_badr_elasticity=False,
        badr_elasticity=2,
    )
    assert (
        cgt.resolve_capital_gains_responses(current, current, "2025").badr_elasticity
        == 1
    )
    static = cgt.resolve_capital_gains_responses(
        dict(current, elasticity=0), current, "2025"
    )
    assert static.convention == "static"
    mtr = cgt.resolve_capital_gains_responses(
        dict(current, mtr_elasticity=-0.7), current, "2025"
    )
    assert (
        mtr.convention,
        mtr.elasticity,
        mtr.badr_elasticity,
        mtr.mtr_elasticity,
    ) == ("mtr", 0, 0, -0.7)
    assert mtr.sources["elasticity"] == "auto_resolved"
    with pytest.raises(ValueError, match="cannot both be nonzero"):
        cgt.resolve_capital_gains_responses(
            dict(current, elasticity=2, mtr_elasticity=-0.7), current, "2025"
        )


def test_capital_gains_measurement_applies_each_system_to_the_same_gains():
    year = period("2025")
    household = {
        "people": {
            "adult": {
                "age": {"2025": 40},
                "employment_income": {"2025": 70_000},
                "capital_gains_before_response": {"2025": 20_000},
            }
        }
    }
    simulation = Simulation(
        situation=household, reform={"gov.hmrc.cgt.higher_rate": {"2025": 0.40}}
    )
    assert not cgt.rules_match_baseline(simulation)
    assert cgt.rules_match_baseline(simulation.baseline)
    # Gains are above the annual exempt amount and the earner is a higher-rate taxpayer.
    assert_allclose(
        cgt.measure_mtr(simulation.baseline, "fixed_gain", year, np.array([20_000])),
        [0.24],
        atol=0.001,
    )
    reform_mtr, baseline_mtr = cgt.measure_capital_gains_mtrs(simulation.persons, year)
    assert_allclose(reform_mtr, [0.40], atol=0.001)
    assert_allclose(baseline_mtr, [0.24], atol=0.001)
    assert_array_equal(
        cgt.measure_capital_gains_mtrs(simulation.baseline.persons, year), [[0], [0]]
    )


def test_restoring_net_income_adds_back_gross_gift_aid_and_pension_relief():
    values = {
        "gift_aid_grossed_up": np.array([125, 0, 25]),
        "pension_contributions_relief": np.array([1_000, 0, 75]),
    }
    actual = net_income_from_adjusted_net_income(
        lambda name, _: values[name], "2025", np.array([30_000, 0, -100])
    )
    assert_array_equal(actual, [31_125, 0, 0])


def test_allowance_goes_to_dividends_when_savings_already_have_a_zero_rate():
    year = period("2025")
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2025": 40},
                    "employment_income": {"2025": 5_000},
                    "savings_interest_income": {"2025": 5_000},
                    "dividend_income": {"2025": 9_000},
                }
            },
            "households": {"home": {"members": ["adult"], "region": {"2025": "WALES"}}},
        }
    )
    person = simulation.persons
    allocation = allocate_deductions(
        person, year, simulation.tax_benefit_system.parameters
    )
    # Of the £12,570 allowance, £5,000 covers pay and £7,570 covers dividends.
    assert_allclose(allocation.savings, [0], atol=0.001)
    assert_allclose(allocation.dividends, [7_570], atol=0.001)
    rest = non_savings_deductions(person, year)
    assert_allclose(rest.earned, [5_000], atol=0.001)
    assert_allclose(rest.relief_against_savings_and_dividends, [0])
    assert_allclose(rest.non_savings_left, [0])


def test_marriage_allowance_rate_test_includes_the_welsh_and_scottish_limits():
    # HMRC's higher rates start at £50,271 and £43,663 respectively in 2025–26.
    rows = [
        ("WALES", 0),
        ("WALES", 50_270),
        ("WALES", 50_271),
        ("SCOTLAND", 43_662),
        ("SCOTLAND", 43_663),
    ]
    people, households = {}, {}
    for i, (region, pay) in enumerate(rows):
        name = str(i)
        people[name] = {"age": {"2025": 40}, "employment_income": {"2025": pay}}
        households[name] = {"members": [name], "region": {"2025": region}}
    simulation = Simulation(situation={"people": people, "households": households})
    assert_array_equal(
        share_meets_marriage_allowance_rate_test(
            simulation.persons, period("2025"), simulation.tax_benefit_system.parameters
        ),
        [True, True, False, True, False],
    )


def test_labour_response_follows_only_ancestors_with_the_same_rules():
    baseline = Node(tax_benefit_system=object())
    reform = Node(tax_benefit_system=object(), parent_branch=baseline)
    branch = Node(tax_benefit_system=reform.tax_benefit_system, parent_branch=reform)
    child = Node(tax_benefit_system=reform.tax_benefit_system, parent_branch=branch)
    assert response_source(child) is reform
    assert response_source(baseline) is baseline


def test_labour_measurement_holds_inputs_in_both_branches_and_reuses_an_open_pair():
    year = period("2025")
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2025": 40},
                    "employment_income_before_lsr": {"2025": 10_000},
                    "capital_gains_before_response": {"2025": 0},
                }
            },
        }
    )
    simulation.baseline.set_input("employment_income_before_lsr", year, [20_000])
    with measurement_branches(simulation.persons, year) as branches:
        for branch in branches:
            assert_array_equal(
                branch.calculate("employment_income_before_lsr", year), [10_000]
            )
            assert_array_equal(
                branch.calculate("capital_gains_before_response", year), [0]
            )
            assert_array_equal(
                branch.calculate("employment_income_behavioral_response", year), [0]
            )
        with measurement_branches(simulation.persons, year) as nested:
            assert nested is branches
    with measurement_branches(simulation.persons, year) as fresh:
        assert fresh is not branches
    assert_array_equal(
        simulation.baseline.calculate("employment_income_before_lsr", year), [20_000]
    )


def test_response_only_settings_leave_the_measured_tax_rules_unchanged():
    def rules(elasticity):
        settings = {"elasticity": {"values": {"2025-04-06": elasticity}}}
        parameters = ParameterNode(
            "root",
            data={"gov": {"simulation": {"capital_gains_responses": settings}}},
        )
        return Node(parameters=parameters, variables={})

    baseline = Node(tax_benefit_system=rules(1.0))
    simulation = Node(tax_benefit_system=rules(0.1), baseline=baseline)
    assert cgt.rules_match_baseline(simulation)
    person = Node(simulation=simulation, count=2)
    assert_array_equal(
        cgt.measure_capital_gains_mtrs(person, period("2025")), [[0, 0], [0, 0]]
    )

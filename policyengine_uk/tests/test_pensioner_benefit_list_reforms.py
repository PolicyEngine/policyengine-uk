import pytest

from policyengine_uk import Simulation


YEAR = 2026
PC = "gov.dwp.pension_credit"
WFP = "gov.dwp.winter_fuel_payment"


def without_list(path, situation):
    return Simulation(situation=situation, reform={path: {"2026-01-01.2100-12-31": []}})


def test_an_empty_earnings_disregard_list_leaves_the_standard_disregard():
    situation = {
        "people": {
            "person": {
                "age": {YEAR: 80},
                "attendance_allowance": {YEAR: 1_000},
                "employment_income": {YEAR: 2_000},
            }
        }
    }
    path = f"{PC}.earnings_disregard.higher.disability_benefits"
    variable = "pension_credit_earnings_disregard"
    assert Simulation(situation=situation).calculate(variable, YEAR)[0] == 1_040
    assert without_list(path, situation).calculate(variable, YEAR)[0] == 260


def test_an_empty_severe_disability_list_qualifies_no_benefit():
    situation = {
        "people": {"person": {"age": {YEAR: 80}, "attendance_allowance": {YEAR: 1_000}}}
    }
    path = f"{PC}.guarantee_credit.severe_disability.relevant_benefits"
    variable = "receives_severe_disability_addition_qualifying_benefit"
    assert Simulation(situation=situation).calculate(variable, YEAR)[0]
    assert not without_list(path, situation).calculate(variable, YEAR)[0]


def test_an_empty_winter_fuel_list_leaves_the_shared_rate():
    situation = {
        "people": {"claimant": {"age": {YEAR: 82}}, "partner": {"age": {YEAR: 78}}},
        "benunits": {
            "couple": {
                "members": ["claimant", "partner"],
                "pension_credit": {YEAR: 100},
            }
        },
        "households": {
            "home": {"members": ["claimant", "partner"], "country": {YEAR: "ENGLAND"}}
        },
    }
    path = f"{WFP}.eligibility.relevant_benefits"
    variable = "winter_fuel_payment"
    assert Simulation(situation=situation).calculate(variable, YEAR).tolist() == [
        300,
        0,
    ]
    assert without_list(path, situation).calculate(variable, YEAR).tolist() == [
        200,
        100,
    ]


@pytest.mark.parametrize("tier", ["", "severe."])
def test_an_empty_child_disability_list_preserves_certified_sight_impairment(tier):
    situation = {
        "people": {
            "claimant": {"age": {YEAR: 80}},
            "child": {"age": {YEAR: 8}, "is_blind": {YEAR: True}},
        },
        "benunits": {"family": {"members": ["claimant", "child"]}},
    }
    path = f"{PC}.guarantee_credit.child.disability.{tier}eligibility"
    variable = "child_minimum_guarantee_addition"
    assert without_list(path, situation).calculate(variable, YEAR)[0] == pytest.approx(
        9_798.88
    )

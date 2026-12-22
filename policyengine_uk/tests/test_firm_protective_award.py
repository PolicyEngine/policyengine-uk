"""Protective award maximum as a firm cost (Employment Rights Act 2025 s.30).

``firm_protective_award_cost`` caps the supplied protected period at
``gov.dbt.employment_rights.collective_redundancy.protective_award_maximum_days``.
A reform of that parameter must move the cost, and the inputs must be hidden
with inert defaults.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
COST = "firm_protective_award_cost"
MAXIMUM_DAYS = (
    "gov.dbt.employment_rights.collective_redundancy.protective_award_maximum_days"
)
INPUTS = (
    "firm_protective_award_employees",
    "firm_protective_award_days",
    "firm_protective_award_weekly_pay",
)


def situation(days):
    return {
        "firms": {
            "company": {
                "firm_protective_award_employees": {YEAR: 10},
                "firm_protective_award_days": {YEAR: days},
                "firm_protective_award_weekly_pay": {YEAR: 700},
            }
        }
    }


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def test_baseline_caps_200_days_at_180():
    """10 x 180 / 7 x 700 = 180,000."""
    simulation = Simulation(situation=situation(200))
    assert values(simulation, COST) == pytest.approx([180_000], abs=0.01)


def test_a_reform_of_the_maximum_moves_the_cost():
    """With the maximum set to 120 days: 10 x 120 / 7 x 700 = 120,000."""
    simulation = Simulation(
        situation=situation(200), reform={MAXIMUM_DAYS: {ALWAYS: 120}}
    )
    assert values(simulation, COST) == pytest.approx([120_000], abs=0.01)


def test_a_reform_below_the_period_leaves_a_short_period_alone():
    """60 days is under a 120-day maximum: 10 x 60 / 7 x 700 = 60,000."""
    simulation = Simulation(
        situation=situation(60), reform={MAXIMUM_DAYS: {ALWAYS: 120}}
    )
    assert values(simulation, COST) == pytest.approx([60_000], abs=0.01)


def test_unset_inputs_give_no_cost():
    simulation = Simulation(
        situation={"firms": {"company": {"firm_paybill": {YEAR: 1_000_000}}}}
    )
    assert values(simulation, COST).tolist() == [0]


def test_inputs_are_hidden_with_inert_defaults():
    system = CountryTaxBenefitSystem()
    for name in INPUTS:
        variable = system.variables[name]
        assert variable.entity.key == "firm"
        assert variable.hidden_input, name
        assert variable.default_value == 0, name
        assert not variable.formulas, name

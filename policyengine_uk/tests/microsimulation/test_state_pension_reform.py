"""Test state pension parameter reforms affect microsimulation outputs."""

import gc

import pytest

from policyengine_uk import Microsimulation

YEAR = 2025


def totals(variables, reform=None):
    """National totals from one simulation, which is released before the next one
    is built. Three at once come close to the test machine's memory."""
    simulation = Microsimulation(reform=reform)
    result = {name: simulation.calculate(name, YEAR).sum() for name in variables}
    del simulation
    gc.collect()
    return result


@pytest.fixture(scope="module")
def baseline():
    return totals(["basic_state_pension", "state_pension", "gov_balance"])


@pytest.mark.microsimulation
def test_basic_state_pension_responds_to_reform(baseline):
    reform = totals(
        ["basic_state_pension"],
        reform={
            "gov.dwp.state_pension.basic_state_pension.amount": {
                "2025-01-01": 84.75,
            }
        },
    )

    assert baseline["basic_state_pension"] > 0
    assert reform["basic_state_pension"] < baseline["basic_state_pension"] * 0.9


@pytest.mark.microsimulation
def test_relative_state_pension_reform_affects_budget(baseline):
    reform = totals(
        ["state_pension", "gov_balance"],
        reform={"gov.contrib.cec.state_pension_increase": -0.1},
    )

    assert baseline["state_pension"] > 0
    assert reform["state_pension"] < baseline["state_pension"] * 0.95
    assert reform["gov_balance"] > baseline["gov_balance"]

import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_removed_unread_benefit_disregard_parameters import (
    LONE_PARENT,
    SITUATION,
    VALID,
    WAYS,
    parameters_and_arrays,
)

PATH = "gov.dwp.ESA.income.earn_disregard"


@pytest.fixture(scope="module")
def baseline():
    return Simulation(situation=SITUATION)


@pytest.mark.parametrize("prefix", ["", "baseline."])
@pytest.mark.parametrize("way", WAYS)
def test_state_after_refusal(baseline, way, prefix):
    simulation = baseline.clone()
    simulation.calculate("housing_benefit", 2025)
    before = parameters_and_arrays(simulation)
    with pytest.raises(ValueError):
        WAYS[way](simulation, VALID, {prefix + PATH: {"2025": 40}})
    amount = simulation.tax_benefit_system.parameters.get_child(LONE_PARENT)("2025")
    same = parameters_and_arrays(simulation) == before
    assert same, f"lone parent disregard is {amount}"

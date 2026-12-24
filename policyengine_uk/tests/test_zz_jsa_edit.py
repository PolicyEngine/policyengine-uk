import pytest
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
from policyengine_uk.tests.test_year_specific_inputs_uprating import (
    JSA_FACTS, JSA_REPORT, JSA_SWITCH, JSA_WEEKS, _observation, _with_person_facts)


@pytest.mark.parametrize("entered", [0.0, 955.50])
def test_edit_between_resets(entered):
    years = [
        _with_person_facts(_observation(2025, JSA_WEEKS, 0), {**JSA_FACTS, JSA_REPORT: 600.0}),
        _with_person_facts(_observation(2026, JSA_WEEKS), {JSA_SWITCH: False, JSA_REPORT: 60.0}),
        _observation(2027, JSA_WEEKS),
    ]
    dataset = UKMultiYearDataset(datasets=years)
    dataset.reset_uprating()
    dataset = apply_uprating(dataset, parameters)
    dataset[2027].person[JSA_REPORT] = entered
    assert Simulation(dataset=dataset.copy()).calculate("jsa_contrib", 2027).item() == entered
    dataset.reset_uprating()
    dataset = apply_uprating(dataset, parameters)
    assert Simulation(dataset=dataset).calculate("jsa_contrib", 2027).item() == entered

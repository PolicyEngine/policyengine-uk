"""A State Pension split follows the population whose inputs it describes."""

import warnings

import pytest

from policyengine_uk.tests.test_state_pension_components import (
    DATA_YEAR,
    calculate,
    projected_simulation,
)
from policyengine_uk.utils.state_pension import (
    ADDON_WEEKLY_BASE,
    FLAT_SHARE,
    StatePensionSplitIgnoredWarning,
)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("edit_before_adoption", [False, True])
def test_adopted_population_keeps_its_split_snapshot(edit_before_adoption):
    people = [{"age": 70, "male": True, "months": 3, "weekly": 100}]
    sim = projected_simulation(people)
    donor = projected_simulation(
        people,
        person_inputs={"is_SP_age": True, FLAT_SHARE: 0, ADDON_WEEKLY_BASE: 100},
    )
    if edit_before_adoption:
        donor.set_input("is_SP_age", DATA_YEAR, [True])
    sim.build_from_populations(donor.populations)
    if not edit_before_adoption:
        with warnings.catch_warnings():
            warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
            assert calculate(sim, "additional_state_pension", DATA_YEAR)[0] == 5200
        sim.set_input("is_SP_age", DATA_YEAR, [True])
    # An equal overwrite is still a post-load edit on either simulation.
    with pytest.warns(StatePensionSplitIgnoredWarning, match="input for is_SP_age"):
        assert calculate(sim, "additional_state_pension", DATA_YEAR)[0] == 0

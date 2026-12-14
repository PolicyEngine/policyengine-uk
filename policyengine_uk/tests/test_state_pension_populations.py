"""A State Pension split follows the population whose inputs it describes."""

import warnings

import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.tests.test_state_pension_components import (
    DATA_YEAR,
    calculate,
    projected_simulation,
    year_dataset,
)
from policyengine_uk.utils.state_pension import (
    ADDON_WEEKLY_BASE,
    FLAT_SHARE,
    StatePensionSplitIgnoredWarning,
)


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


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


def test_adoption_rejects_a_different_pension_data_year():
    people = [{"age": 70, "male": True, "months": 3, "weekly": 140.60}]
    first = {FLAT_SHARE: 0.5, ADDON_WEEKLY_BASE: 30.0}
    later = {FLAT_SHARE: 0.0, ADDON_WEEKLY_BASE: 140.60}
    donor = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                year_dataset(people, 2024, person_inputs=first),
                year_dataset(people, 2025, person_inputs=later),
            ]
        )
    )
    recipient = Microsimulation(dataset=year_dataset(people, 2025))
    assert calculate(donor, "additional_state_pension", 2025)[0] == pytest.approx(
        1586.52, abs=0.01
    )
    with pytest.raises(ValueError, match="State Pension.*2024.*2025"):
        recipient.build_from_populations(donor.populations)
    assert calculate(recipient, "additional_state_pension", 2025)[0] == 0

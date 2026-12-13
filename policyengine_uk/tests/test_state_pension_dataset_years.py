"""A supplied State Pension split describes the report in the data year only."""

import numpy as np
import pytest

from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset, filter_dataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.tests.test_state_pension_components import (
    COMPONENTS,
    calculate,
    year_dataset,
)
from policyengine_uk.tests.test_stored_draw_core_route import core_file
from policyengine_uk.utils.state_pension import (
    ADDON_WEEKLY_BASE,
    FLAT_SHARE,
    StatePensionSplitIgnoredWarning,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

PAIR = {FLAT_SHARE: 1.0, ADDON_WEEKLY_BASE: 0.0}


def projected():
    # The full new State Pension in 2024. By 2026 the rate has grown faster
    # than the dataset's CPI-uprated report, so the original pair no longer fits.
    observed = year_dataset(
        [{"age": 70, "male": True, "months": 3, "weekly": 221.20}],
        2024,
        person_inputs={**PAIR, "attends_private_school": False},
    )
    return extend_single_year_dataset(observed, parameters, end_year=2026)


def test_projection_stores_the_split_only_in_the_data_year():
    dataset = projected()
    assert PAIR.keys() <= set(dataset[2024].person)
    for year in (2025, 2026):
        assert PAIR.keys().isdisjoint(dataset[year].person)


@pytest.mark.parametrize("explicit_copy", [False, True])
def test_filter_dataset_keeps_the_split_only_in_the_data_year(explicit_copy):
    dataset = projected()
    if explicit_copy:
        # An external multi-year dataset may still repeat the pair.
        dataset[2026].person = dataset[2026].person.assign(**PAIR)
    sim = Microsimulation(dataset=dataset)
    extract = filter_dataset(sim, household_id=0, year=2024)
    assert extract.person[list(PAIR)].iloc[0].to_dict() == PAIR
    original = Microsimulation(dataset=extract)
    assert calculate(original, "new_state_pension", 2024)[0] == pytest.approx(
        221.20 * 52
    )
    for name in COMPONENTS:
        np.testing.assert_array_equal(
            calculate(original, name, 2024), calculate(sim, name, 2024)
        )

    with pytest.warns(StatePensionSplitIgnoredWarning, match="2024.*2026"):
        extract = filter_dataset(sim, household_id=0, year=2026)
        later = Microsimulation(dataset=extract)
        pension = calculate(later, "new_state_pension", 2026)
    assert PAIR.keys().isdisjoint(extract.person)
    assert calculate(later, "additional_state_pension", 2026)[0] == 0
    np.testing.assert_allclose(pension, extract.person.state_pension_reported)


def test_export_does_not_move_a_split_to_a_new_data_year():
    sim = Microsimulation(dataset=projected())
    original = UKSingleYearDataset.from_simulation(sim, fiscal_year=2024)
    assert original.person[list(PAIR)].iloc[0].to_dict() == PAIR
    later = UKSingleYearDataset.from_simulation(sim, fiscal_year=2026)
    assert PAIR.keys().isdisjoint(later.person)


@pytest.mark.parametrize("name", PAIR)
def test_core_export_ignores_a_later_only_split_input(name, tmp_path):
    path = core_file(
        tmp_path / "core.h5",
        count=1,
        columns={name: {2026: [0.0]}},
        years=(2024, 2026),
    )
    sim = Simulation(dataset=path)
    assert sim.calculate("state_pension", 2024).tolist() == [0]
    assert PAIR.keys().isdisjoint(sim.dataset[2024].person)

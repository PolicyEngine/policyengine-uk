"""A supplied State Pension split describes the report in the data year only."""

import warnings

import numpy as np
import pytest

from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset, filter_dataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_state_pension_components import (
    COMPONENTS,
    calculate,
    flat_rates,
    year_dataset,
)
from policyengine_uk.tests.test_state_pension_legal_split import (
    nobody_is_over_state_pension_age,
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


def test_components_use_first_pair_even_when_next_year_has_its_own():
    people = [{"age": 70, "male": True, "months": 3, "weekly": 140.60}]
    original = {FLAT_SHARE: 0.5, ADDON_WEEKLY_BASE: 30.0}
    later = {FLAT_SHARE: 0.0, ADDON_WEEKLY_BASE: 140.60}
    dataset = UKMultiYearDataset(
        datasets=[
            year_dataset(people, 2024, person_inputs=original),
            year_dataset(people, 2025, person_inputs=later),
        ]
    )
    sim = Microsimulation(dataset=apply_uprating(dataset, parameters))
    for year, stored in [(2024, original), (2025, later)]:
        for name, value in stored.items():
            assert calculate(sim, name, year)[0] == pytest.approx(value)
        assert calculate(sim, "new_state_pension", year)[0] == pytest.approx(
            0.5 * flat_rates(sim, year)["NEW"] * 52
        )
        assert calculate(sim, "additional_state_pension", year)[0] == pytest.approx(
            30 * 52 * (1 if year == 2024 else 1.017), abs=0.01
        )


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


@pytest.mark.parametrize("year", [2025, 2026])
def test_export_does_not_move_a_split_to_a_new_data_year(year):
    sim = Microsimulation(dataset=projected())
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        original = UKSingleYearDataset.from_simulation(sim, fiscal_year=2024)
    assert original.person[list(PAIR)].iloc[0].to_dict() == PAIR
    options = {} if year == 2025 else {"fiscal_year": year}
    with pytest.warns(StatePensionSplitIgnoredWarning, match=f"2024.*{year}"):
        later = UKSingleYearDataset.from_simulation(sim, **options)
    assert PAIR.keys().isdisjoint(later.person)
    reloaded = Microsimulation(dataset=later)
    np.testing.assert_allclose(
        calculate(reloaded, "new_state_pension", year),
        later.person.state_pension_reported,
    )


def export_source(**kwargs):
    # Half the basic rate plus £30, exactly representable in float32.
    people = [{"age": 75, "male": True, "months": 3, "weekly": 114.75}] * 2
    inputs = {FLAT_SHARE: 0.5, ADDON_WEEKLY_BASE: 30.0, "is_SP_age": True}
    return Microsimulation(
        dataset=year_dataset(people, 2024, person_inputs=inputs), **kwargs
    )


def export_inputs(sim, route):
    if route == "frame":
        return sim.to_input_dataframe()
    return UKSingleYearDataset.from_simulation(sim, fiscal_year=2024)


@pytest.mark.parametrize("route", ["frame", "dataset"])
@pytest.mark.parametrize("equal", [False, True], ids=["changed", "equal"])
@pytest.mark.parametrize(
    "sample_baseline", [False, True], ids=["main", "sampled-baseline"]
)
def test_export_checks_age_values_before_reloading_pair(route, equal, sample_baseline):
    source = export_source(scenario=Scenario() if sample_baseline else None)
    sim = source.baseline if sample_baseline else source
    sim.set_input("is_SP_age", 2024, [True, equal])
    if sample_baseline:
        source.subsample(n=1, seed=3)
        sim = source.baseline
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", StatePensionSplitIgnoredWarning)
        exported = export_inputs(sim, route)
    reloaded = Microsimulation(dataset=exported)
    additional = calculate(reloaded, "additional_state_pension", 2024)
    np.testing.assert_array_equal(additional, 1560 if equal else 0)
    assert calculate(reloaded, "is_SP_age", 2024)[-1] == equal
    columns = set(reloaded.dataset[2024].person)
    assert columns.intersection(PAIR) == (set(PAIR) if equal else set())
    # from_simulation may calculate a component and give the normal
    # post-load warning even for an equal write. Only a changed value
    # should trigger the export warning and omit the pair.
    messages = [
        str(w.message)
        for w in caught
        if issubclass(w.category, StatePensionSplitIgnoredWarning)
        and "drops" in str(w.message)
    ]
    if equal:
        assert not messages
    else:
        assert any("is_SP_age" in message and "2024" in message for message in messages)


@pytest.mark.parametrize("route", ["frame", "dataset"])
def test_export_keeps_pair_disabled_only_by_reform(route):
    with pytest.warns(StatePensionSplitIgnoredWarning):
        sim = export_source(reform={"gov.dwp.state_pension.age.male.age": 1080})
        assert calculate(sim, "additional_state_pension", 2024)[0] == 0
    reloaded = Microsimulation(dataset=export_inputs(sim, route))
    assert calculate(reloaded, "additional_state_pension", 2024)[0] == 1560


def test_reform_export_does_not_move_later_eligibility_to_the_data_year():
    dataset = projected()
    dataset[2025].person = dataset[2025].person.assign(is_SP_age=True)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        sim = Microsimulation(dataset=dataset, reform=nobody_is_over_state_pension_age)
        assert calculate(sim, "state_pension", 2024)[0] == 0
    exported = UKSingleYearDataset.from_simulation(sim, fiscal_year=2024)
    assert "is_SP_age" not in exported.person
    assert PAIR.keys() <= set(exported.person)
    reloaded = Microsimulation(dataset=exported)
    assert calculate(reloaded, "new_state_pension", 2024)[0] == pytest.approx(
        221.2 * 52
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="E15: loading an earlier whole-year input moves the frame's data year",
)
def test_earlier_whole_year_input_keeps_pension_data_year_on_reload():
    sim = export_source()
    sim.set_input("hours_worked", 2023, [0, 0])
    frame = sim.to_input_dataframe()
    assert "hours_worked__2023" in frame
    reloaded = Microsimulation(dataset=frame)
    assert calculate(sim, "additional_state_pension", 2024)[0] == 1560
    np.testing.assert_array_equal(
        calculate(reloaded, "state_pension", 2024),
        calculate(sim, "state_pension", 2024),
    )
    assert min(reloaded.dataset.years) == 2024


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


@pytest.mark.parametrize("route", ["frame", "dataset"])
def test_export_keeps_a_new_age_override_but_drops_the_pair(route):
    sim = Microsimulation(dataset=projected())
    sim.set_input("is_SP_age", 2024, [False])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", StatePensionSplitIgnoredWarning)
        exported = export_inputs(sim, route)
    reloaded = Microsimulation(dataset=exported)
    assert calculate(reloaded, "state_pension", 2024)[0] == 0
    assert PAIR.keys().isdisjoint(reloaded.dataset[2024].person)
    assert any("is_SP_age" in str(w.message) for w in caught)

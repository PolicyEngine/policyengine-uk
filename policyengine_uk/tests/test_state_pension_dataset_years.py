"""A supplied State Pension split describes the report in the data year only."""

import tomllib
import warnings

import numpy as np
import pytest
from policyengine_core.reforms import Reform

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
    pensioner,
    split_for_records,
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


def drawn_birthdays():
    people = [pensioner(73, 160), pensioner(73, 180)]
    inputs = split_for_records(people, ["BASIC", "NEW"])
    dataset = year_dataset(people, 2024, person_inputs=inputs)
    dataset.person = dataset.person.drop(columns="months_since_last_birthday").assign(
        attends_private_school=False
    )
    sim = Microsimulation(dataset=dataset)
    assert calculate(sim, "months_since_last_birthday", 2024).tolist() == [9, 3]
    return sim


@pytest.mark.parametrize("route", ["sample", "frame", "dataset"])
def test_subsample_distinguishes_edited_and_fitted_birthdays(route):
    sim = drawn_birthdays()
    sim.set_input("age", 2024, [73, 74])
    assert calculate(sim, "months_since_last_birthday", 2024)[0] == 6
    sim.subsample(n=1, seed=0)
    assert calculate(sim, "age", 2024).tolist() == [73]
    if route == "sample":
        # The dataset retains the original ages, so it needs the original draw.
        exported = sim.dataset
        assert exported[2024].person.months_since_last_birthday.tolist() == [9]
        assert PAIR.keys() <= set(exported[2024].person)
        expected = "BASIC"
    else:
        with pytest.warns(
            StatePensionSplitIgnoredWarning, match="drops.*months_since_last_birthday"
        ):
            exported = export_inputs(sim, route)
        expected = "NEW"
    reloaded = Microsimulation(dataset=exported)
    assert calculate(reloaded, "state_pension_type", 2024).tolist() == [expected]
    assert calculate(reloaded, "state_pension", 2024)[0] == 160 * 52
    if route != "sample":
        assert PAIR.keys().isdisjoint(reloaded.dataset[2024].person)


def test_filter_dataset_drops_pair_with_edited_draw():
    sim = drawn_birthdays()
    sim.set_input("months_since_last_birthday", 2024, [6, 3])
    with pytest.warns(
        StatePensionSplitIgnoredWarning, match="drops.*months_since_last_birthday"
    ):
        extract = filter_dataset(sim, household_id=0, year=2024)
    assert PAIR.keys().isdisjoint(extract.person)
    assert extract.person.months_since_last_birthday.tolist() == [6]
    assert (
        calculate(Microsimulation(dataset=extract), "new_state_pension", 2024)[0]
        == 160 * 52
    )


@pytest.mark.parametrize("name", ["is_SP_age", *PAIR, "state_pension_reported"])
def test_export_reads_recorded_pension_inputs_under_reform(name):
    class Neutralize(Reform):
        def apply(self):
            self.neutralize_variable(name)

    sim = export_source()
    sim.apply_reform(Neutralize)
    exported = export_inputs(sim, "dataset")
    for variable, value in {
        "is_SP_age": True,
        FLAT_SHARE: 0.5,
        ADDON_WEEKLY_BASE: 30,
        "state_pension_reported": 5967,
    }.items():
        np.testing.assert_array_equal(exported.person[variable], value)
    np.testing.assert_array_equal(
        calculate(Microsimulation(dataset=exported), "additional_state_pension", 2024),
        1560,
    )


@pytest.mark.parametrize("edit", [False, True])
def test_export_carries_adopted_report_even_if_split_dropped(edit):
    dataset = year_dataset([pensioner(75, 0)] * 2, 2024)
    dataset.person = dataset.person.drop(columns="state_pension_reported")
    sim = Microsimulation(dataset=dataset)
    donor = export_source()
    sim.build_from_populations(donor.populations)
    if edit:
        sim.set_input("is_SP_age", 2024, [False, True])
    exported = export_inputs(sim, "dataset")
    assert "state_pension_reported" in exported.person
    np.testing.assert_array_equal(exported.person.state_pension_reported, 5967)
    assert PAIR.keys().isdisjoint(exported.person) == edit
    assert (
        calculate(Microsimulation(dataset=exported), "state_pension", 2024)[1] == 5967
    )


@pytest.mark.parametrize("route", ["frame", "dataset"])
@pytest.mark.parametrize(
    "change", ["state_pension_reported", "months_since_last_birthday"]
)
def test_export_drops_pair_for_changed_report_or_removed_input(route, change):
    if change == "state_pension_reported":
        sim = export_source()
        sim.set_input("is_SP_age", 2024, [True, True])
        sim.set_input(change, 2024, [5000, 5967])
        assert calculate(sim, "state_pension", 2024)[0] == 5000
    else:
        people = [{**pensioner(73, 160), "months": 9}]
        sim = Microsimulation(
            dataset=year_dataset(
                people, 2024, person_inputs=split_for_records(people, ["BASIC"])
            )
        )
        sim.delete_arrays(change, 2024)
    with pytest.warns(StatePensionSplitIgnoredWarning, match=f"drops.*{change}"):
        exported = export_inputs(sim, route)
    reloaded = Microsimulation(dataset=exported)
    assert PAIR.keys().isdisjoint(reloaded.dataset[2024].person)
    assert calculate(reloaded, "state_pension", 2024)[0] == (
        5000 if change == "state_pension_reported" else 160 * 52
    )


def test_computed_frame_exports_only_recorded_split_years():
    sim = Microsimulation(dataset=projected())
    for name in PAIR:
        calculate(sim, name, 2026)
    frame = sim.to_input_dataframe(include_computed_variables=True)
    for name, value in PAIR.items():
        assert f"{name}__2026" not in frame
        assert frame[f"{name}__2024"].tolist() == [value]


def test_e15_allowlist_names_tracking_issue(pytestconfig):
    allowlist = pytestconfig.inipath.parent / ".github/test_outcome_allowlist.toml"
    entries = tomllib.loads(allowlist.read_text())["allow"]
    entry = next(
        item
        for item in entries
        if item["nodeid"].endswith(
            "::test_earlier_whole_year_input_keeps_pension_data_year_on_reload"
        )
    )
    assert "#3078" in entry["why"]

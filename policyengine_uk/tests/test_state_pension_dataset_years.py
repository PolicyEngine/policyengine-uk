"""A supplied State Pension split describes the report in the data year only."""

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
    parts,
    pensioner,
    split_for_records,
    stored_basic_situation,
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


@pytest.mark.parametrize("year", [2026, 2033])
def test_direct_read_uses_the_data_year_split_without_a_later_store(year):
    sim = export_source()
    assert calculate(sim, FLAT_SHARE, year).tolist() == [0.5, 0.5]
    assert calculate(sim, ADDON_WEEKLY_BASE, year).tolist() == [30, 30]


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
    if route == "dataset":
        return UKSingleYearDataset.from_simulation(sim, fiscal_year=2024)
    return sim.to_input_dataframe(include_computed_variables=route == "computed")


def reload_without_split(exported, year=2024):
    if isinstance(exported, UKSingleYearDataset):
        assert PAIR.keys().isdisjoint(exported.person)
    else:
        assert all(column.partition("__")[0] not in PAIR for column in exported)
    reloaded = Microsimulation(dataset=exported)
    assert PAIR.keys().isdisjoint(reloaded.dataset[year].person)
    # The float32 report at £221.20 a week can exceed the cap by £0.000635.
    np.testing.assert_allclose(
        calculate(reloaded, "additional_state_pension", year), 0, atol=0.001
    )
    return reloaded


@pytest.mark.parametrize("route", ["frame", "dataset"])
@pytest.mark.parametrize("equal", [False, True], ids=["changed", "equal"])
@pytest.mark.parametrize(
    "sample_baseline", [False, True], ids=["main", "sampled-baseline"]
)
def test_export_drops_split_after_eligibility_write(route, equal, sample_baseline):
    source = export_source(scenario=Scenario() if sample_baseline else None)
    sim = source.baseline if sample_baseline else source
    sim.set_input("is_SP_age", 2024, [True, equal])
    if sample_baseline:
        source.subsample(n=1, seed=3)
        sim = source.baseline
    with pytest.warns(StatePensionSplitIgnoredWarning, match="drops.*2024.*is_SP_age"):
        exported = export_inputs(sim, route)
    reloaded = reload_without_split(exported)
    assert calculate(reloaded, "basic_state_pension", 2024)[-1] == pytest.approx(
        5967 if equal else 0
    )


@pytest.mark.parametrize("route", ["frame", "dataset"])
@pytest.mark.parametrize(
    "name,values",
    [
        ("state_pension_reported", [5000, 5967]),
        ("state_pension_reported_excluding_age_addition", [5000, 5967]),
        (ADDON_WEEKLY_BASE, [40, 30]),
        (ADDON_WEEKLY_BASE, None),
        (FLAT_SHARE, [0.5, 0.5]),
        ("months_since_last_birthday", None),
    ],
)
def test_export_drops_edited_or_incomplete_split(route, name, values):
    if name == "months_since_last_birthday":
        people = [{**pensioner(73, 160), "months": 9}]
        sim = Microsimulation(
            dataset=year_dataset(
                people, 2024, person_inputs=split_for_records(people, ["BASIC"])
            )
        )
    else:
        sim = export_source()
        if name != FLAT_SHARE:
            # The equal write disables validation of the edited pair in the source.
            sim.set_input("is_SP_age", 2024, [True, True])
    if values is None:
        sim.delete_arrays(name, 2024)
        sim._invalidate_all_caches()
    else:
        sim.set_input(name, 2024, values)
    with pytest.warns(StatePensionSplitIgnoredWarning, match=f"drops.*{name}"):
        exported = export_inputs(sim, route)
    assert any(key[0] == FLAT_SHARE for key in sim._user_input_keys)
    reloaded = reload_without_split(exported)
    # A single-year dataset calculates only the original input variables.
    expected = 5967
    if name == "months_since_last_birthday":
        expected = 8320
    elif (
        name.startswith("state_pension_reported")
        and name in reloaded.dataset[2024].person
    ):
        expected = 5000
    assert calculate(reloaded, "state_pension", 2024)[0] == pytest.approx(expected)


@pytest.mark.parametrize("route", ["frame", "dataset"])
def test_export_under_type_reform(route):
    class NeutralizeEligibility(Reform):
        def apply(self):
            self.neutralize_variable("is_SP_age")

    sim = export_source()
    sim.apply_reform(NeutralizeEligibility)
    if route == "frame":
        # Input frames carry recorded eligibility. A single-year dataset
        # carries calculated eligibility, which the reform changed to False.
        reloaded = Microsimulation(dataset=export_inputs(sim, route))
        assert calculate(reloaded, "additional_state_pension", 2024)[0] == 1560
    else:
        with pytest.warns(StatePensionSplitIgnoredWarning, match="drops.*type"):
            exported = export_inputs(sim, route)
        assert not exported.person.is_SP_age.any()
        reloaded = reload_without_split(exported)
        np.testing.assert_array_equal(calculate(reloaded, "state_pension", 2024), 0)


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


@pytest.mark.parametrize("route", ["frame", "computed", "dataset"])
def test_export_drops_every_split_year_after_a_new_age_override(route):
    sim = Microsimulation(dataset=projected())
    sim.set_input("is_SP_age", 2024, [False])
    for name in PAIR:
        calculate(sim, name, 2026)
    with pytest.warns(StatePensionSplitIgnoredWarning, match="drops.*is_SP_age"):
        exported = export_inputs(sim, route)
    reloaded = reload_without_split(exported)
    eligible = calculate(reloaded, "is_SP_age", 2024)[0]
    assert calculate(reloaded, "state_pension", 2024)[0] == pytest.approx(
        221.2 * 52 if eligible else 0
    )


def test_computed_frame_keeps_calculated_split_columns_when_unchanged():
    sim = export_source()
    for name in PAIR:
        calculate(sim, name, 2026)
    frame = sim.to_input_dataframe(include_computed_variables=True)
    for name in PAIR:
        assert f"{name}__2026" in frame
        assert f"{name}__2026" not in sim.to_input_dataframe()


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


def birthday_draw_branch(*, stored=False, **inputs):
    # A zero flat share still fits if the draw changes someone's pension type.
    dataset = year_dataset(
        [pensioner(73, 160)] * 2,
        2024,
        person_inputs={FLAT_SHARE: 0, ADDON_WEEKLY_BASE: 160, **inputs},
    )
    if not stored:
        dataset.person = dataset.person.drop(columns="months_since_last_birthday")
    # Keep just 2024 so an ID edit cannot conflict with projected years on reload.
    source = Microsimulation(dataset=UKMultiYearDataset(datasets=[dataset]))
    return source.get_branch("draw")


@pytest.mark.parametrize(
    "name,values,months",
    [
        ("household_weight", [1, 0], [6, 0]),
        ("person_weight", [1, 0], [6, 0]),
        ("person_id", [1, 0], [3, 9]),
        pytest.param("household_weight", [1, 1], [9, 3], id="equal"),
    ],
)
def test_birthday_draw_write_drops_split(name, values, months):
    sim = birthday_draw_branch()
    birthday = "months_since_last_birthday"
    assert calculate(sim, birthday, 2024).tolist() == [9, 3]
    sim.set_input(name, 2024, values)
    assert calculate(sim, birthday, 2024).tolist() == months
    with pytest.warns(StatePensionSplitIgnoredWarning, match=f"input for {name}"):
        result = parts(sim, 2024)
    basic = np.array(months) > 6
    np.testing.assert_array_equal(result, [8320 * basic, 8320 * ~basic, [0, 0], [0, 0]])
    with pytest.warns(StatePensionSplitIgnoredWarning, match=f"drops.*{name}"):
        frame = sim.to_input_dataframe()
    reloaded = reload_without_split(frame)
    np.testing.assert_array_equal(parts(reloaded, 2024), result)


@pytest.mark.parametrize("stored", [True, False], ids=["stored", "no-write"])
def test_birthday_draw_inputs_keep_split(stored):
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        if stored:
            sim = birthday_draw_branch(stored=True)
            sim.set_input("household_weight", 2024, [1, 0])
        else:
            sim = birthday_draw_branch(person_weight=1)
        sim._invalidate_all_caches()
        frame = sim.to_input_dataframe()
        assert all(f"{name}__2024" in frame for name in PAIR)
        for current in (sim, Microsimulation(dataset=frame)):
            np.testing.assert_array_equal(
                calculate(current, "additional_state_pension", 2024), [8320, 8320]
            )


@pytest.mark.parametrize("edit", ["age", "months_since_last_birthday", None])
def test_sample_without_stored_birthdays_drops_the_split(edit):
    sim = drawn_birthdays()
    if edit:
        sim.set_input(edit, 2024, [73, 74] if edit == "age" else [6, 3])
    with pytest.warns(
        StatePensionSplitIgnoredWarning, match="months_since_last_birthday"
    ):
        sim.subsample(n=1, seed=0)
    assert PAIR.keys().isdisjoint(sim.dataset[2024].person)
    assert not any(name in PAIR for name, _, _ in sim._user_input_keys)
    for reloaded in (
        sim,
        Microsimulation(dataset=sim.dataset),
        reload_without_split(sim.to_input_dataframe()),
        reload_without_split(UKSingleYearDataset.from_simulation(sim, 2024)),
    ):
        np.testing.assert_array_equal(parts(reloaded, 2024)[:, 0], [0, 8320, 0, 0])


@pytest.mark.parametrize("edited", [False, True])
def test_filter_dataset_drops_split_without_a_stored_birthday(edited):
    sim = drawn_birthdays()
    if edited:
        sim.set_input("months_since_last_birthday", 2024, [6, 3])
    with pytest.warns(
        StatePensionSplitIgnoredWarning, match="drops.*months_since_last_birthday"
    ):
        extract = filter_dataset(sim, household_id=0, year=2024)
    assert extract.person.months_since_last_birthday.tolist() == [6 if edited else 9]
    reloaded = reload_without_split(extract)
    name = "new_state_pension" if edited else "basic_state_pension"
    assert calculate(reloaded, name, 2024)[0] == pytest.approx(8320)


@pytest.mark.parametrize("first_pair", [False, True])
@pytest.mark.parametrize("demographics", [False, True])
def test_adoption_drops_every_year_including_a_later_only_pair(
    first_pair, demographics
):
    people = [pensioner(70, 140.60)]
    first = {FLAT_SHARE: 0.5, ADDON_WEEKLY_BASE: 30} if first_pair else {}
    later = {FLAT_SHARE: 0, ADDON_WEEKLY_BASE: 140.60}
    second = year_dataset(people, 2025, person_inputs=later)
    if not demographics:
        second.person = second.person.drop(
            columns=["age", "gender", "months_since_last_birthday"]
        )
    donor = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                year_dataset(people, 2024, person_inputs=first),
                second,
            ]
        )
    )
    recipient = Microsimulation(dataset=year_dataset(people, 2025))
    expected = [0, 5986.50, 1586.52, 0] if first_pair else [0, 7610.33, 0, 0]
    np.testing.assert_allclose(parts(donor, 2025)[:, 0], expected, atol=0.01)
    with pytest.warns(StatePensionSplitIgnoredWarning, match="build_from_populations"):
        recipient.build_from_populations(donor.populations)
    assert not any(name in PAIR for name, _, _ in recipient._user_input_keys)
    reloaded = reload_without_split(
        UKSingleYearDataset.from_simulation(recipient, 2025), 2025
    )
    for sim in (recipient, reloaded):
        np.testing.assert_allclose(
            parts(sim, 2025)[:, 0], [0, 7311.20, 0, 0], atol=0.01
        )
    assert calculate(donor, ADDON_WEEKLY_BASE, 2025)[0] == pytest.approx(140.60)
    np.testing.assert_allclose(parts(donor, 2025)[:, 0], expected, atol=0.01)


@pytest.mark.parametrize("has_report", [False, True])
def test_adoption_keeps_recipient_dataset_and_drops_donor_split(has_report):
    dataset = year_dataset([pensioner(75, 0)] * 2, 2024)
    if not has_report:
        dataset.person = dataset.person.drop(columns="state_pension_reported")
    sim = Microsimulation(dataset=dataset)
    source = sim.dataset
    donor = export_source()
    with pytest.warns(StatePensionSplitIgnoredWarning, match="another simulation"):
        sim.build_from_populations(donor.populations)
    assert sim.dataset is source
    assert calculate(donor, "additional_state_pension", 2024)[0] == 1560
    assert calculate(sim, "basic_state_pension", 2024)[0] == pytest.approx(5967)
    frame = reload_without_split(sim.to_input_dataframe())
    assert calculate(frame, "basic_state_pension", 2024)[0] == pytest.approx(5967)
    # Main's single-year exporter still selects the recipient's input names.
    exported = reload_without_split(UKSingleYearDataset.from_simulation(sim, 2024))
    assert calculate(exported, "basic_state_pension", 2024)[0] == pytest.approx(
        5967 if has_report else 0
    )


def test_ordinary_population_routes_keep_the_split(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        source = export_source(scenario=Scenario())
        path = str(tmp_path / "source.h5")
        source.dataset.save(path)
        sampled = source.clone()
        sampled.subsample(n=1, seed=0)
        reformed = export_source()
        reformed.apply_reform(
            {"gov.dwp.state_pension.age.male.age": {"2027-01-01.2100-12-31": 1080}}
        )
        for sim in (
            source,
            source.clone(),
            source.get_branch("unchanged"),
            source.baseline,
            sampled,
            sampled.baseline,
            reformed,
            Microsimulation(dataset=source.dataset.copy()),
            Microsimulation(dataset=source.to_input_dataframe()),
            Microsimulation(dataset=path),
            stored_basic_situation(114.75, {FLAT_SHARE: 0.5, ADDON_WEEKLY_BASE: 30}),
        ):
            assert calculate(sim, "additional_state_pension", 2024)[0] == 1560
            assert f"{FLAT_SHARE}__2024" in sim.to_input_dataframe()

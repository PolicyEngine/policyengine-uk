"""A dataset split must still describe the person wherever it is read."""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import period
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset, filter_dataset
from policyengine_uk.model_api import Variable
from policyengine_uk.tests.test_state_pension_components import calculate, year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import (
    ADDON_WEEKLY,
    FLAT_SHARE,
    MALE_PENSION_AGE,
    abolish,
    parts,
    pension_reform_before_data_load,
    pensioner,
)
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

BIRTHDAY = "months_since_last_birthday"
TYPE = "state_pension_type"
FITTED = "state_pension_split_type"
REPORT = "state_pension_reported"
NET = "state_pension_reported_excluding_age_addition"
SPLIT = {FLAT_SHARE, ADDON_WEEKLY, FITTED}
NEW_CAP = [0, 8320, 0, 0]
ALL_ADDITIONAL = [0, 0, 8320, 0]


def observed(*, drawn=False):
    # A zero share still adds up after retyping. Only the stored type
    # distinguishes an obsolete split from a valid one.
    people = [dict(pensioner(73, 160), months=9)]
    types = ["BASIC"]
    if drawn:
        people.append(pensioner(73, 160))
        types.append("NEW")
    inputs = {FLAT_SHARE: 0, ADDON_WEEKLY: 160, FITTED: types}
    data = year_dataset(people, 2024, person_inputs=inputs)
    if drawn:
        data.person = data.person.drop(columns=BIRTHDAY)
    return data


def from_year(data, **kwargs):
    return Microsimulation(dataset=UKMultiYearDataset(datasets=[data]), **kwargs)


def assert_retyped(sim, *, two=False):
    assert calculate(sim, TYPE, 2024).tolist() == ["NEW"] * (2 if two else 1)
    expected = [NEW_CAP, ALL_ADDITIONAL] if two else [NEW_CAP]
    np.testing.assert_allclose(parts(sim, 2024).T, expected, atol=0.001)


def check_reload(data, *, two=False):
    with pytest.warns(StatePensionSplitIgnoredWarning):
        sim = Microsimulation(dataset=data)
        assert_retyped(sim, two=two)


def test_deleted_birthday_changes_the_fitted_type():
    sim = from_year(observed())
    np.testing.assert_array_equal(parts(sim, 2024)[:, 0], ALL_ADDITIONAL)
    sim.delete_arrays(BIRTHDAY, 2024)
    sim.reset_calculations()
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert_retyped(sim)
    assert calculate(sim, "state_pension", 2026)[0] == pytest.approx(9076.02, abs=0.01)
    for exported in (
        sim.to_input_dataframe(),
        UKSingleYearDataset.from_simulation(sim, 2024),
    ):
        check_reload(exported)


def test_multi_year_weight_write_retypes_only_the_first_man():
    data = observed(drawn=True)
    data.household = data.household.drop(columns="household_weight")
    sim = from_year(data).get_branch("weights")
    assert calculate(sim, BIRTHDAY, 2024).tolist() == [9, 3]
    sim.set_input("household_weight", "year:2024:2", [1, 0])
    assert calculate(sim, BIRTHDAY, 2024).tolist() == [6, 0]
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert_retyped(sim, two=True)
    check_reload(sim.to_input_dataframe(), two=True)


def test_raw_person_weight_and_two_resets_use_the_live_type():
    sim = from_year(observed(drawn=True))
    sim.reset_calculations()
    sim.get_holder("person_weight").put_in_cache(np.array([1, 0]), period(2024))
    frame = sim.to_input_dataframe(include_computed_variables=True)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert_retyped(sim, two=True)
    check_reload(frame, two=True)

    # Reset must keep the raw override without promoting it to an input.
    sim.reset_calculations()
    sim.reset_calculations()
    assert_retyped(sim, two=True)


def test_computed_frame_carries_a_reformed_type_and_the_original_split():
    sim = from_year(observed())
    sim.apply_reform({MALE_PENSION_AGE: 792})
    sim.drop_computed_arrays()
    assert calculate(sim, TYPE, 2024).tolist() == ["NEW"]
    frame = sim.to_input_dataframe(include_computed_variables=True)
    # A computed component would override the split on reload.
    assert "additional_state_pension__2024" not in frame
    assert f"{TYPE}__2024" in frame
    check_reload(frame)


def test_birthday_neutralised_before_loading_is_missing_on_frame_reload():
    class NeutraliseBirthday(Reform):
        def apply(self):
            self.neutralize_variable(BIRTHDAY)

    with pytest.warns(StatePensionSplitIgnoredWarning):
        sim = from_year(
            observed(), scenario=pension_reform_before_data_load(NeutraliseBirthday)
        )
        assert_retyped(sim)
    frame = sim.to_input_dataframe()
    assert f"{BIRTHDAY}__2024" not in frame
    check_reload(frame)


def test_abolishing_birthday_changes_type_on_calculation_and_export():
    sim = from_year(observed())
    sim.apply_reform(abolish(BIRTHDAY))
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert_retyped(sim)
    check_reload(UKSingleYearDataset.from_simulation(sim, 2024))


def test_household_subset_exports_redraw_the_birthday_on_reload():
    sim = from_year(observed(drawn=True))
    assert calculate(sim, BIRTHDAY, 2024).tolist() == [9, 3]
    with household_subset(sim, "first", np.array([True, False])) as subset:
        branch = subset.simulation
        assert calculate(branch, BIRTHDAY, 2024).tolist() == [9]
        check_reload(branch.to_input_dataframe())
        check_reload(UKSingleYearDataset.from_simulation(branch, 2024))


def test_rebuilt_dataset_export_keeps_the_birthday_it_loaded():
    data = observed()
    data.person = data.person.drop(columns=BIRTHDAY)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        sim = from_year(data)
        assert_retyped(sim)
    sim.build_from_multi_year_dataset(UKMultiYearDataset(datasets=[observed()]))
    np.testing.assert_array_equal(parts(sim, 2024)[:, 0], ALL_ADDITIONAL)
    # The first build held no birthday. The rebuild supplied one, so the export
    # carries it and the split still matches its type.
    exported = UKSingleYearDataset.from_simulation(sim, 2024)
    assert exported.person[BIRTHDAY].tolist() == [9]
    np.testing.assert_array_equal(
        parts(from_year(exported), 2024)[:, 0], ALL_ADDITIONAL
    )


def test_reset_uprating_drops_a_later_split_with_its_demographics():
    base = year_dataset([pensioner(75, 160)], 2024)
    later = year_dataset(
        [pensioner(70, 160)],
        2025,
        person_inputs={FLAT_SHARE: 0, ADDON_WEEKLY: 160, FITTED: "NEW"},
    )
    data = UKMultiYearDataset(datasets=[base, later])
    data.reset_uprating()
    assert SPLIT.isdisjoint(data[2025].person)
    np.testing.assert_allclose(
        parts(from_year(data[2025]), 2025)[:, 0], [8320, 0, 0, 0]
    )


def test_computed_dictionary_after_weight_write_retypes_only_the_first_man():
    sim = from_year(observed(drawn=True)).get_branch("weights")
    sim.set_input("household_weight", 2024, [1, 0])
    sim.drop_computed_arrays()
    columns = sim.to_input_dict(include_computed_variables=True)
    # Export before a computed component can become an override.
    assert "additional_state_pension" not in columns
    frame = pd.DataFrame(
        {
            f"{name}__{year}": values
            for name, periods in columns.items()
            for year, values in periods.items()
        }
    )
    check_reload(frame, two=True)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert_retyped(sim, two=True)


def basic_observations():
    # Half of the 2024 basic rate plus £30 a week is £5,967 a year.
    return year_dataset(
        [pensioner(75, 114.75)] * 2,
        2024,
        person_inputs={
            FLAT_SHARE: 0.5,
            ADDON_WEEKLY: 30,
            FITTED: "BASIC",
            "is_SP_age": True,
        },
    )


def test_earlier_whole_year_input_keeps_pension_data_year_on_reload():
    sim = Microsimulation(dataset=basic_observations())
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


@pytest.mark.parametrize("name,new", [(REPORT, 5000), (NET, 5000), (ADDON_WEEKLY, 40)])
def test_an_edited_report_or_addon_is_checked_again_on_each_export(name, new):
    sim = from_year(basic_observations())
    sim.set_input(REPORT, 2024, [5967, 5967])
    np.testing.assert_array_equal(
        calculate(sim, "additional_state_pension", 2024), [1560] * 2
    )
    sim.set_input("is_SP_age", 2024, [True, True])
    sim.set_input(name, 2024, [new, 30 if name == ADDON_WEEKLY else 5967])

    def check(current, total):
        np.testing.assert_allclose(
            parts(current, 2024).T,
            [[total, 0, 0, 0], [4407, 0, 1560, 0]],
            atol=0.001,
        )

    expected = 5967 if name == ADDON_WEEKLY else 5000
    with pytest.warns(StatePensionSplitIgnoredWarning):
        check(sim, expected)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        check(Microsimulation(dataset=sim.to_input_dataframe()), expected)
    exported = UKSingleYearDataset.from_simulation(sim, 2024)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        check(from_year(exported), expected)


def test_export_of_an_incomplete_split_checks_the_inputs_that_arrive():
    sim = from_year(basic_observations())
    sim.set_input("is_SP_age", 2024, [True, True])
    sim.delete_arrays(ADDON_WEEKLY, 2024)
    sim.reset_calculations()
    with pytest.raises(ValueError, match=ADDON_WEEKLY):
        parts(Microsimulation(dataset=sim.to_input_dataframe()), 2024)
    single = UKSingleYearDataset.from_simulation(sim, 2024)
    assert SPLIT.isdisjoint(single.person)
    np.testing.assert_allclose(
        calculate(from_year(single), "basic_state_pension", 2024), 5967
    )


def test_reformed_eligibility_is_checked_where_it_is_exported():
    class NeutraliseEligibility(Reform):
        def apply(self):
            self.neutralize_variable("is_SP_age")

    sim = from_year(basic_observations())
    sim.apply_reform(NeutraliseEligibility)
    recorded = Microsimulation(dataset=sim.to_input_dataframe())
    np.testing.assert_array_equal(
        calculate(recorded, "additional_state_pension", 2024), [1560] * 2
    )
    with pytest.warns(StatePensionSplitIgnoredWarning):
        single = UKSingleYearDataset.from_simulation(sim, 2024)
        np.testing.assert_array_equal(parts(from_year(single), 2024), 0)


def test_computed_split_columns_in_a_later_year_cannot_replace_the_fitted_year():
    sim = from_year(basic_observations())
    for name in SPLIT:
        calculate(sim, name, 2026)
    frame = sim.to_input_dataframe(include_computed_variables=True)
    for name in SPLIT:
        assert f"{name}__2026" in frame
    reloaded = Microsimulation(dataset=frame)
    np.testing.assert_array_equal(parts(reloaded, 2026), parts(sim, 2026))


def test_sample_after_age_edit_and_its_exports_recheck_the_draw():
    sim = from_year(observed(drawn=True))
    assert calculate(sim, BIRTHDAY, 2024).tolist() == [9, 3]
    sim.set_input("age", 2024, [73, 74])
    sim.subsample(n=1, seed=0)
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert_retyped(sim)
    check_reload(sim.dataset)
    check_reload(sim.to_input_dataframe())
    check_reload(UKSingleYearDataset.from_simulation(sim, 2024))


def test_sample_after_weight_reform_keeps_a_matching_split():
    class DoubleWeight(Reform):
        def apply(self):
            class person_weight(Variable):
                def formula(person, period, parameters):
                    return person.filled_array(2)

            self.update_variable(person_weight)

    data = year_dataset(
        [pensioner(70, 200)],
        2024,
        person_inputs={FLAT_SHARE: 0, ADDON_WEEKLY: 200, FITTED: "NEW"},
    )
    data.person = data.person.drop(columns=BIRTHDAY)
    sim = from_year(data, scenario=pension_reform_before_data_load(DoubleWeight))
    np.testing.assert_array_equal(parts(sim, 2024)[:, 0], [0, 0, 10400, 0])
    sim.subsample(n=1, seed=0)
    np.testing.assert_array_equal(parts(sim, 2024)[:, 0], [0, 0, 10400, 0])


def test_extract_with_edited_birthday_rechecks_the_fitted_type():
    data = observed(drawn=True)
    data.person = data.person.assign(attends_private_school=False)
    sim = from_year(data)
    sim.set_input(BIRTHDAY, 2024, [6, 3])
    extract = filter_dataset(sim, household_id=0, year=2024)
    assert extract.person[BIRTHDAY].tolist() == [6]
    check_reload(extract)


@pytest.mark.parametrize(
    "age,year,weekly", [(75, 2026, 160), (82, 2033, 0.25), (83, 2034, 160)]
)
def test_missing_projected_birthdays_use_the_samples_live_draw(age, year, weekly):
    people = [pensioner(age, weekly), pensioner(age, 180)]
    inputs = {
        FLAT_SHARE: 0,
        ADDON_WEEKLY: np.array([weekly, 180]) - (0.25 if age >= 80 else 0),
        FITTED: "BASIC",
    }

    def sample(inputs):
        data = year_dataset(people, 2024, person_inputs=inputs)
        data.person = data.person.drop(columns=BIRTHDAY)
        sim = Microsimulation(dataset=data)
        holder = sim.get_holder(BIRTHDAY)
        assert not holder.get_input_periods(sim.branch_name)
        if year == 2034:
            # A calculated cache is not an actual input that Core may carry.
            holder.put_in_cache(
                np.array([6, 6], dtype=np.float32),
                period(2033),
                sim.branch_name,
                derived=True,
            )
            np.testing.assert_array_equal(
                holder.get_array(period(2033), sim.branch_name), [6, 6]
            )
            assert holder.is_derived(period(2033), sim.branch_name)
            assert not holder.get_input_periods(sim.branch_name)
        assert calculate(sim, BIRTHDAY, year)[0] == pytest.approx(9)
        sim.subsample(n=1, seed=0)
        assert calculate(sim, BIRTHDAY, year)[0] == pytest.approx(6)
        assert calculate(sim, TYPE, year).tolist() == ["NEW"]
        return parts(sim, year)

    np.testing.assert_array_equal(sample(inputs), sample({}))


@pytest.mark.parametrize(
    "age,weekly,months,kind", [(0, 0, 11, "NONE"), (75, 160, 9, "BASIC")]
)
def test_a_split_does_not_extend_a_one_year_birthday_override(
    age, weekly, months, kind
):
    people = [dict(pensioner(age, weekly), months=months)]
    inputs = {FLAT_SHARE: 0, ADDON_WEEKLY: weekly, FITTED: kind}
    supplied = from_year(year_dataset(people, 2024, person_inputs=inputs))
    default = from_year(year_dataset(people, 2024))
    for sim in (supplied, default):
        np.testing.assert_array_equal(calculate(sim, BIRTHDAY, 2024), [months])
        # The 2024 phase lasts one year because an actual later input replaces it.
        sim.set_input(BIRTHDAY, 2025, [6])
    for year in (2026, 2033):
        for sim in (supplied, default):
            np.testing.assert_array_equal(calculate(sim, BIRTHDAY, year), [6])
            expected_type = "NONE" if kind == "NONE" else "NEW"
            assert calculate(sim, TYPE, year).tolist() == [expected_type]
        for name in (
            BIRTHDAY,
            TYPE,
            "state_pension",
            "extended_childcare_entitlement_term_share",
        ):
            np.testing.assert_array_equal(
                calculate(supplied, name, year), calculate(default, name, year)
            )


def test_adopted_split_is_exported_with_the_report_it_splits():
    data = basic_observations()
    data.person = data.person.drop(columns=REPORT).assign(
        **{FLAT_SHARE: 0, ADDON_WEEKLY: 0}, attends_private_school=False
    )
    data.household = data.household.assign(household_weight=2)
    recipient = from_year(data)
    original = recipient.clone()
    donor = Microsimulation(dataset=basic_observations())
    recipient.build_from_populations(donor.populations)
    assert calculate(recipient, "additional_state_pension", 2024)[0] == 1560
    # The export names the donor's inputs, so the report goes with the split
    # that was fitted to it, and the file reloads as the donor's own does.
    for year in (2024, 2025):
        exported = UKSingleYearDataset.from_simulation(recipient, year)
        assert SPLIT.intersection(exported.person) == (SPLIT if year == 2024 else set())
        assert REPORT in exported.person
        reloaded = parts(from_year(exported), year)
        donors = UKSingleYearDataset.from_simulation(donor, year)
        np.testing.assert_array_equal(reloaded, parts(from_year(donors), year))
        if year == 2024:
            # Half of £169.50 and £30 a week, for 52 weeks.
            np.testing.assert_allclose(reloaded.T, [[4407, 0, 1560, 0]] * 2, atol=0.001)

    # A split without a report must never create a pension on reload.
    recipient.delete_arrays(REPORT)
    for year in (2024, 2025):
        exported = UKSingleYearDataset.from_simulation(recipient, year)
        assert SPLIT.intersection(exported.person) == (SPLIT if year == 2024 else set())
        assert REPORT not in exported.person
        np.testing.assert_array_equal(parts(from_year(exported), year), 0)

    recipient.build_from_populations(original.populations)
    extract = filter_dataset(recipient, household_id=0, year=2024)
    assert extract.household.household_weight.tolist() == [2]
    np.testing.assert_array_equal(parts(from_year(extract), 2024), 0)


@pytest.mark.parametrize("first_split", [False, True])
@pytest.mark.parametrize("later_age", [None, 70, 75])
def test_adoption_checks_the_split_for_the_donors_data_year(first_split, later_age):
    people = [pensioner(70, 140.60)]
    first = {FLAT_SHARE: 0.5, ADDON_WEEKLY: 30, FITTED: "NEW"}
    later = {FLAT_SHARE: 0, ADDON_WEEKLY: 140.60, FITTED: "NEW"}
    second = year_dataset(people, 2025, person_inputs=later)
    if later_age is None:
        second.person = second.person.drop(columns=["age", "gender", BIRTHDAY])
    else:
        second.person = second.person.assign(age=later_age)
    donor = Microsimulation(
        dataset=UKMultiYearDataset(
            datasets=[
                year_dataset(people, 2024, person_inputs=first if first_split else {}),
                second,
            ]
        )
    )
    recipient = from_year(year_dataset(people, 2025, person_inputs=later))
    recipient.build_from_populations(donor.populations)
    recipient.reset_calculations()
    # The report is £140.60 a week in the donor's first year, 2024. The full
    # rates are £169.50 basic and £221.20 new in 2024, £176.45 and £230.25 in
    # 2025. A man aged 75 in 2025 has the basic type, so the 2024 split for the
    # new type does not apply to him.
    if later_age == 75:
        paid = [140.60 / 169.50 * 176.45 * 52, 0, 0, 0]
    elif first_split:
        # Half the new rate, and £30 raised by 1.7% (SI 2025/295).
        paid = [0, 0.5 * 230.25 * 52, 30 * 1.017 * 52, 0]
    else:
        paid = [0, 140.60 / 221.20 * 230.25 * 52, 0, 0]
    for sim in (donor, recipient):
        np.testing.assert_allclose(parts(sim, 2025)[:, 0], paid, atol=0.02)
    # A file for 2025 alone has 2025 as its data year, and that year's split.
    exported = from_year(UKSingleYearDataset.from_simulation(recipient, 2025))
    expected = [7311.2, 0, 0, 0] if later_age == 75 else [0, 0, 7311.2, 0]
    np.testing.assert_allclose(parts(exported, 2025)[:, 0], expected, atol=0.01)


@pytest.mark.parametrize("year", [2034, 2040])
def test_actual_birthday_inputs_carry_after_the_projected_horizon(year):
    people = [pensioner(83, 160), pensioner(83, 180)]
    data = year_dataset(people, 2024)
    data.person = data.person.drop(columns=BIRTHDAY)
    sim = Microsimulation(dataset=data)
    holder = sim.get_holder(BIRTHDAY)
    branch = sim.branch_name
    assert not holder.get_input_periods(branch)
    assert max(sim.dataset.years) < 2033
    sim.set_input(BIRTHDAY, 2033, [5, 5])
    assert period(2033) in holder.get_input_periods(branch)
    requested = period(year)
    assert holder.get_array(requested, branch) is None
    variable = sim.tax_benefit_system.get_variable(BIRTHDAY)
    population = sim.get_variable_population(BIRTHDAY)
    assert (
        variable.get_formula(requested)(
            population, requested, sim.tax_benefit_system.parameters
        )
        is None
    )
    np.testing.assert_array_equal(calculate(sim, BIRTHDAY, year), [5, 5])
    sim.subsample(n=1, seed=0)
    np.testing.assert_array_equal(calculate(sim, BIRTHDAY, year), [5])

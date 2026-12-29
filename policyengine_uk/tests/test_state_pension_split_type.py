"""Fitted types, exact-year exports and cache changes in synthetic simulations."""

import warnings

import h5py
import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.tests.test_bsp_dataset_projection import InMemoryCore, core_arrays
from policyengine_uk.tests.test_state_pension_components import (
    calculate,
    year_dataset,
    situation,
    COMPONENTS,
)
from policyengine_uk.tests.test_state_pension_dataset_years import (
    FITTED,
    TYPE,
    REPORT,
    SPLIT,
    BIRTHDAY,
    observed,
    from_year,
    basic_observations,
)
from policyengine_uk.tests.test_state_pension_legal_split import (
    FLAT_SHARE,
    ADDON_WEEKLY,
    abolish,
    cpi_ratio,
    parts,
    pensioner,
    neutralize_additional_state_pension,
)
from policyengine_uk.tests.test_stored_draw_core_route import core_file
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
D = 2024
TRIPLE = {FLAT_SHARE: 0, ADDON_WEEKLY: 160, FITTED: "BASIC"}


def test_mixed_household_does_not_fill_a_missing_type():
    data = situation(75, "BASIC", 160, 2025)
    data["people"]["other"] = situation(75, "BASIC", 160, 2025)["people"]["person"]
    data["people"]["person"].update({name: {2025: v} for name, v in TRIPLE.items()})
    data["benunits"]["benunit"]["members"].append("other")
    data["households"]["household"]["members"].append("other")
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        sim = Simulation(situation=data)
        assert SPLIT <= set(sim.dataset.person)
        assert calculate(sim, FITTED, 2025).tolist() == ["BASIC", "NOT_SUPPLIED"]
        np.testing.assert_array_equal(
            parts(sim, 2025)[:3], [[0, 8320], [0, 0], [8320, 0]]
        )


def test_neutralised_type_never_matches():
    class Neutralise(Reform):
        def apply(self):
            self.neutralize_variable(FITTED)

    sim = from_year(observed())
    sim.apply_reform(Neutralise)
    with pytest.warns(StatePensionSplitIgnoredWarning, match="type"):
        np.testing.assert_array_equal(parts(sim, D)[:, 0], [8320, 0, 0, 0])


@pytest.mark.parametrize("when", [None, 2023, 2025, "year:2024:2"])
def test_only_the_exact_year_supplies_a_type(when):
    sim = from_year(observed())
    sim.delete_arrays(FITTED)
    if when:
        sim.set_input(FITTED, when, ["BASIC"])
    with pytest.warns(StatePensionSplitIgnoredWarning, match="type"):
        np.testing.assert_array_equal(parts(sim, D)[:, 0], [8320, 0, 0, 0])


def test_later_single_year_export_omits_the_split_without_warning():
    sim = Microsimulation(dataset=observed())
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        later = UKSingleYearDataset.from_simulation(sim, 2026)
        assert SPLIT.isdisjoint(later.person)
        assert calculate(from_year(later), "state_pension", 2026)[0] > 0


def test_late_type_completes_the_export():
    data = observed()
    data.person = data.person.drop(columns=FITTED)
    sim = from_year(data)
    sim.set_input(FITTED, D, ["BASIC"])
    exported = UKSingleYearDataset.from_simulation(sim, D)
    assert SPLIT <= set(exported.person)
    assert parts(from_year(exported), D)[2, 0] == 8320


@pytest.mark.parametrize("deleted", sorted(SPLIT))
def test_single_year_export_after_deletion_omits_all_three(deleted):
    sim = from_year(observed())
    sim.delete_arrays(deleted, D)
    exported = UKSingleYearDataset.from_simulation(sim, D)
    assert SPLIT.isdisjoint(exported.person)


def test_later_explicit_triple_is_exported_but_components_still_read_d():
    sim = from_year(basic_observations())
    for name, v in {**TRIPLE, ADDON_WEEKLY: 114.75}.items():
        sim.set_input(name, 2025, [v, v])
    later = UKSingleYearDataset.from_simulation(sim, 2025)
    assert SPLIT <= set(later.person)
    assert later.person[ADDON_WEEKLY].tolist() == [114.75, 114.75]
    assert parts(sim, 2025)[2, 0] == pytest.approx(1560 * cpi_ratio(sim, 2025))
    assert parts(from_year(later), 2025)[2, 0] == pytest.approx(5967)


def test_core_dataset_rebuild_keeps_the_fitted_split(tmp_path):
    path = core_file(tmp_path / "synthetic.h5", count=1, years=(D,))
    with h5py.File(path, "a") as file:
        file["age/2024"][:] = [75]
        for name, v in {**TRIPLE, REPORT: 8320}.items():
            file.create_dataset(
                f"{name}/{D}", data=[v.encode() if isinstance(v, str) else v]
            )
    sim = Simulation(dataset=path)
    assert SPLIT <= set(sim.dataset[D].person)
    assert parts(sim, D)[2, 0] == 8320


def test_projection_and_reset_keep_the_triple_only_at_d():
    sim = Microsimulation(dataset=observed())
    data = sim.dataset
    for reset in (False, True):
        if reset:
            data[2025].person = data[2025].person.assign(**TRIPLE)
            data.reset_uprating()
        assert SPLIT <= set(data[D].person)
        for year in data.years:
            if year != D:
                assert SPLIT.isdisjoint(data[year].person)


@pytest.mark.parametrize("name", ["gender", "household_weight", "person_weight"])
def test_deletion_refreshes_a_cached_type(name):
    if name == "gender":
        data = year_dataset(
            [dict(pensioner(72, 160, False), months=0)], D, person_inputs=TRIPLE
        )
        before, after = "BASIC", "NEW"
    else:
        data = observed(drawn=True)
        table = data.household if name == "household_weight" else data.person
        table[name] = [1, 0]
        data.person[FITTED] = ["NEW", "NEW"]
        before, after = "NEW", "BASIC"
    sim = from_year(data)
    assert calculate(sim, TYPE, D)[0] == before
    assert parts(sim, D)[2, 0] == 8320
    sim.delete_arrays(name, D)
    assert calculate(sim, TYPE, D)[0] == after
    with pytest.warns(StatePensionSplitIgnoredWarning):
        assert parts(sim, D)[2, 0] == 0


def test_deleting_person_ids_refreshes_the_order_of_the_birthday_draw():
    sim = from_year(observed(drawn=True))
    assert calculate(sim, BIRTHDAY, D).tolist() == [9, 3]
    np.testing.assert_array_equal(parts(sim, D)[2], [8320, 8320])
    sim.delete_arrays("person_id", D)
    assert calculate(sim, BIRTHDAY, D).tolist() == [3, 9]
    with pytest.warns(StatePensionSplitIgnoredWarning):
        np.testing.assert_array_equal(parts(sim, D)[2], [0, 0])


def test_marginal_rate_branch_can_delete_unrelated_values():
    sim = from_year(observed())
    sim.set_input("employment_income", D, [30000])
    assert parts(sim, D)[2, 0] == 8320
    branch = sim.get_branch("unrelated")
    branch.delete_arrays("state_pension_age_addition")
    assert not branch._external_input_change_pending
    assert calculate(sim, "marginal_tax_rate", D).tolist() == [0.19999998807907104]
    assert parts(sim, D)[2, 0] == 8320


def test_rejected_addon_never_overflows_its_neighbour():
    data = basic_observations()
    data.person[ADDON_WEEKLY] = [1e38, 30]
    with np.errstate(over="raise"), pytest.warns(StatePensionSplitIgnoredWarning):
        sim = from_year(data)
        np.testing.assert_array_equal(
            parts(sim, D)[:3], [[5967, 4407], [0, 0], [0, 1560]]
        )


@pytest.mark.parametrize("override", ["stored", "redefined", "abolished"])
def test_component_override_bypasses_invalid_values(override):
    data = situation(75, "BASIC", 160, D)
    person = data["people"]["person"]
    person[FLAT_SHARE] = {D: 2}
    reform = None
    if override == "stored":
        person["additional_state_pension"] = {D: 0}
    elif override == "redefined":
        reform = neutralize_additional_state_pension
    else:
        reform = abolish("additional_state_pension")
    with pytest.warns(StatePensionSplitIgnoredWarning):
        sim = Simulation(situation=data, reform=reform)
        assert calculate(sim, "basic_state_pension", D)[0] == 8320


def test_first_split_on_a_branch_during_parent_calculation():
    class Probe(Reform):
        def apply(self):
            class branch_split_probe(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Additional pension on a new branch"

                def formula(person, period, parameters):
                    assert person("additional_state_pension", period)[0] == 0
                    branch = person.simulation.get_branch("first_split")
                    for name, value in TRIPLE.items():
                        branch.set_input(name, period, [value])
                    return branch.calculate("additional_state_pension", period)

            self.add_variable(branch_split_probe)

    sim = Simulation(situation=situation(75, "BASIC", 160, D), reform=Probe)
    assert calculate(sim, "branch_split_probe", D)[0] == 8320
    assert calculate(sim, "additional_state_pension", D)[0] == 0


def test_crossing_eighty_changes_the_net_report_but_not_the_type():
    sim = from_year(basic_observations())
    sim.set_input("age", D, [79, 79])
    np.testing.assert_array_equal(parts(sim, D)[2], [1560, 1560])
    sim.set_input("age", D, [80, 79])
    assert calculate(sim, TYPE, D).tolist() == ["BASIC", "BASIC"]
    with pytest.warns(StatePensionSplitIgnoredWarning, match="1 .*add up"):
        np.testing.assert_array_equal(
            parts(sim, D).T, [[5954, 0, 0, 13], [4407, 0, 1560, 0]]
        )


def test_warning_counts_positive_reports_once_by_reason():
    data = year_dataset(
        [pensioner(75, v) for v in (160, 160, 160, 0, 0, 160, 160)],
        D,
        person_inputs={
            FITTED: [
                "NEW",
                "NOT_SUPPLIED",
                "BASIC",
                "NEW",
                "BASIC",
                "NOT_SUPPLIED",
                "BASIC",
            ],
            FLAT_SHARE: 0,
            ADDON_WEEKLY: [150, 160, 150, 160, 160, 0, 160],
        },
    )
    with pytest.warns(StatePensionSplitIgnoredWarning) as caught:
        sim = from_year(data)
        for year in (D, 2025, 2026):
            parts(sim, year)
            sim.reset_calculations()
    messages = [
        str(w.message) for w in caught if w.category == StatePensionSplitIgnoredWarning
    ]
    assert len(messages) == 1
    assert "2 type" in messages[0] and "1 split" in messages[0]
    np.testing.assert_array_equal(parts(sim, D)[2], [0, 0, 0, 0, 0, 0, 8320])


def test_no_warning_for_zero_reports_or_empty_unsupplied_pairs():
    data = year_dataset(
        [pensioner(75, 0), pensioner(75, 160)],
        D,
        person_inputs={
            FITTED: ["NEW", "NOT_SUPPLIED"],
            FLAT_SHARE: 0,
            ADDON_WEEKLY: [160, 0],
        },
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        np.testing.assert_array_equal(parts(from_year(data), D)[0], [0, 8320])


@pytest.mark.parametrize("name", [REPORT, FLAT_SHARE, ADDON_WEEKLY])
@pytest.mark.parametrize("value", [np.inf, -np.inf, -1])
def test_impossible_values_are_named(name, value):
    data = basic_observations()
    data.person[name] = [data.person[name][0], value]
    with pytest.raises(ValueError, match=rf"{name} at row 1 in {D}"):
        parts(from_year(data), D)


def test_nonzero_share_on_stored_none_is_invalid_even_after_retyping():
    data = basic_observations()
    data.person[FITTED] = ["BASIC", "NONE"]
    with pytest.raises(ValueError, match=rf"{FLAT_SHARE} at row 1 in {D} .*NONE"):
        parts(from_year(data), D)


@pytest.mark.parametrize("missing", [FLAT_SHARE, ADDON_WEEKLY])
def test_one_missing_half_names_input_row_and_year(missing):
    data = basic_observations()
    data.person = data.person.drop(columns=missing)
    with pytest.raises(ValueError, match=rf"{missing} .*{D} .*row 0"):
        parts(from_year(data), D)


@pytest.mark.parametrize("weekly", [169.50, 100])
def test_zero_addon_refit_with_strict_underflow(weekly):
    data = situation(75, "BASIC", weekly, D)
    data["people"]["person"].update(
        {FITTED: {D: "BASIC"}, FLAT_SHARE: {D: weekly / 169.50}, ADDON_WEEKLY: {D: 0}}
    )
    sim = Simulation(situation=data)
    with np.errstate(under="raise"):
        assert calculate(sim, "additional_state_pension", D)[0] == 0


def test_default_split_preserves_the_unmodified_projected_birthday():
    people = [dict(pensioner(82, 160), months=8)]
    plain = Microsimulation(dataset=year_dataset(people, D))
    inputs = {name: calculate(plain, name, D) for name in (FLAT_SHARE, ADDON_WEEKLY)}
    inputs[FITTED] = calculate(plain, TYPE, D)
    supplied = Microsimulation(dataset=year_dataset(people, D, person_inputs=inputs))
    for name in (BIRTHDAY, TYPE, *COMPONENTS, "state_pension"):
        np.testing.assert_array_equal(
            calculate(supplied, name, 2033), calculate(plain, name, 2033)
        )


class BranchBasicPension(Reform):
    def apply(self):
        types = self.variables[TYPE].possible_values

        class state_pension_type(Variable):
            def formula(person, period, parameters):
                return np.where(person("is_SP_age", period), types.BASIC, types.NONE)

        class branch_gross_pension(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR
            label = "Pension after storing basic pension on a branch"

            def formula(person, period, parameters):
                person("additional_state_pension", period)
                person("new_state_pension", period)
                branch = person.simulation.get_branch("stored_basic")
                branch.set_input("basic_state_pension", period, [8320])
                return branch.calculate("state_pension", period)

        self.update_variable(state_pension_type)
        self.add_variable(branch_gross_pension)


def test_branch_component_write_discards_both_cached_siblings():
    sim = from_year(observed())
    sim.apply_reform(BranchBasicPension)
    assert calculate(sim, "branch_gross_pension", D).tolist() == [8320]


def core_pension(**inputs):
    data = year_dataset([pensioner(75, 114.75)], D, person_inputs=inputs)
    source = InMemoryCore(core_arrays(data))
    source.years = [D]
    return Simulation(dataset=source)


def test_late_type_completes_the_core_dataset_split():
    sim = core_pension(**{FLAT_SHARE: 0.5, ADDON_WEEKLY: 30})
    sim.set_input(FITTED, D, ["BASIC"])
    np.testing.assert_array_equal(parts(sim, D)[:, 0], [4407, 0, 1560, 0])
    assert SPLIT <= set(UKSingleYearDataset.from_simulation(sim, D).person)


def test_core_dataset_pair_without_a_type_warns():
    with pytest.warns(StatePensionSplitIgnoredWarning, match="1 type"):
        sim = core_pension(**{FLAT_SHARE: 0.5, ADDON_WEEKLY: 30})
        np.testing.assert_array_equal(parts(sim, D)[:, 0], [5967, 0, 0, 0])
    assert SPLIT.isdisjoint(UKSingleYearDataset.from_simulation(sim, D).person)


def test_core_dataset_share_without_an_addon_raises():
    with pytest.raises(ValueError, match=rf"{ADDON_WEEKLY} .*{D}"):
        parts(core_pension(**{FLAT_SHARE: 0.5}), D)


@pytest.mark.parametrize("omitted", sorted(SPLIT))
def test_situation_snapshot_keeps_each_supplied_split_input(omitted):
    data = situation(75, "BASIC", 160, 2025)
    for name, value in TRIPLE.items():
        if name != omitted:
            data["people"]["person"][name] = {2025: value}
    sim = Simulation(situation=data)
    assert SPLIT.intersection(sim.dataset.person) == SPLIT - {omitted}
    assert SPLIT.isdisjoint(UKSingleYearDataset.from_simulation(sim, 2025).person)


class TypeFromCareHours(Reform):
    def apply(self):
        types = self.variables[TYPE].possible_values

        class state_pension_type(Variable):
            def formula(person, period, parameters):
                return np.where(
                    person("care_hours", period) > 0, types.BASIC, types.NEW
                )

        self.update_variable(state_pension_type)


def test_deleting_an_input_to_a_reformed_type_matches_a_fresh_calculation():
    sim = from_year(observed())
    sim.apply_reform(TypeFromCareHours)
    sim.set_input("care_hours", D, [1])
    assert calculate(sim, TYPE, D).tolist() == ["BASIC"]
    calculate(sim, "state_pension", D)
    sim.delete_arrays("care_hours", D)
    fresh = from_year(observed())
    fresh.apply_reform(TypeFromCareHours)
    assert (
        calculate(sim, TYPE, D).tolist()
        == calculate(fresh, TYPE, D).tolist()
        == ["NEW"]
    )
    np.testing.assert_array_equal(parts(sim, D), parts(fresh, D))
    np.testing.assert_array_equal(parts(sim, D)[:, 0], [0, 8320, 0, 0])


def abolished_split(name):
    sim = core_pension(**{FITTED: "BASIC", FLAT_SHARE: 0.5, ADDON_WEEKLY: 30})
    sim.apply_reform(abolish(name))
    return sim


def test_abolished_fitted_type_defaults_and_warns():
    sim = abolished_split(FITTED)
    assert calculate(sim, FITTED, D).tolist() == ["NOT_SUPPLIED"]
    with pytest.warns(StatePensionSplitIgnoredWarning, match="1 type"):
        np.testing.assert_array_equal(parts(sim, D)[:, 0], [5967, 0, 0, 0])


@pytest.mark.parametrize("name", [FLAT_SHARE, ADDON_WEEKLY])
def test_abolished_monetary_input_is_missing(name):
    sim = abolished_split(name)
    with pytest.raises(ValueError, match=rf"{name} .*{D} .*row 0"):
        parts(sim, D)


@pytest.mark.parametrize("name", sorted(SPLIT))
def test_single_year_export_omits_the_split_if_an_input_is_abolished(name):
    sim = abolished_split(name)
    assert SPLIT.isdisjoint(UKSingleYearDataset.from_simulation(sim, D).person)


def mixed_pensioners(missing):
    data = situation(75, "BASIC", 160, D)
    data["people"]["other"] = situation(75, "BASIC", 160, D)["people"]["person"]
    for person in data["people"].values():
        person.update({name: {D: value} for name, value in TRIPLE.items()})
    del data["people"]["other"][missing]
    data["benunits"]["benunit"]["members"].append("other")
    data["households"]["household"]["members"].append("other")
    return data


@pytest.mark.parametrize("missing", [FLAT_SHARE, ADDON_WEEKLY])
def test_omitted_amount_in_a_mixed_household_is_not_a_supplied_zero(missing):
    sim = Simulation(situation=mixed_pensioners(missing))
    with pytest.raises(ValueError, match=rf"{missing} .*{D} .*row 1"):
        parts(sim, D)
    exported = UKSingleYearDataset.from_simulation(sim, D)
    assert exported.person[FITTED].tolist() == ["BASIC", "NOT_SUPPLIED"]
    assert exported.person[ADDON_WEEKLY].tolist() == [160, 0]
    sim.set_input(missing, D, [TRIPLE[missing]] * 2)
    np.testing.assert_array_equal(parts(sim, D)[2], [8320, 8320])

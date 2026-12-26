"""State Pension splits after formula writes, situation loads and exports."""

import warnings
from unittest.mock import patch

import numpy as np
import pytest
from policyengine_core.periods import period
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, filter_dataset
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.tests.test_bsp_dataset_projection import InMemoryCore, core_arrays
from policyengine_uk.tests.test_state_pension_components import situation, year_dataset
from policyengine_uk.tests.test_state_pension_legal_split import abolish, pensioner
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.measurement_branches import measurement_branch
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

D = 2024
BASIC = "basic_state_pension"
ADDITIONAL = "additional_state_pension"
SHARE = "state_pension_flat_share"
ADDON = "state_pension_addon_weekly_base"
FITTED = "state_pension_split_type"


def split(weekly):
    return {SHARE: 0, ADDON: weekly, FITTED: "BASIC"}


def household(weekly=100, year=D):
    data = situation(75, "BASIC", weekly, year)
    data["people"]["person"].update(
        {name: {year: value} for name, value in split(weekly).items()}
    )
    return data


def reformed_pension(reform):
    data = year_dataset(
        [dict(pensioner(73, 160), months=9)], D, person_inputs=split(160)
    )
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[data]))
    sim.apply_reform(reform)
    return sim


@pytest.mark.parametrize("clone", [False, True])
def test_component_write_refreshes_dependants(clone):
    class BasicPension(Reform):
        def apply(self):
            types = self.variables["state_pension_type"].possible_values

            class state_pension_type(Variable):
                def formula(person, period, parameters):
                    return np.where(
                        person("is_SP_age", period), types.BASIC, types.NONE
                    )

            class paid_additional(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Additional pension paid"

                def formula(person, period, parameters):
                    return person(ADDITIONAL, period)

            class pension_total(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Pension after storing basic pension"

                def formula(person, period, parameters):
                    assert person("paid_additional", period)[0] == 8320
                    branch = person.simulation.get_branch("stored")
                    branch.set_input(BASIC, period, [8320])
                    if clone:
                        branch = branch.clone()
                    return branch.calculate(BASIC, period) + branch.calculate(
                        "paid_additional", period
                    )

            self.update_variable(state_pension_type)
            self.add_variable(paid_additional)
            self.add_variable(pension_total)

    sim = reformed_pension(BasicPension)
    assert sim.calculate("pension_total", D)[0] == 8320
    assert sim.calculate("paid_additional", D)[0] == 8320


@pytest.mark.parametrize("route", ["parent", "measurement", "branch"])
def test_branch_write_refreshes_reformed_type(route):
    class TypeFromCareHours(Reform):
        def apply(self):
            types = self.variables["state_pension_type"].possible_values

            class state_pension_type(Variable):
                def formula(person, period, parameters):
                    return np.where(
                        person("care_hours", period) > 0, types.BASIC, types.NEW
                    )

            class pension_without_care(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "New pension without care"

                def formula(person, period, parameters):
                    if route == "measurement":
                        branch = measurement_branch(
                            person.simulation, "no_care", period, {"care_hours": [0]}
                        )
                    else:
                        branch = person.simulation
                        if route == "parent":
                            branch = branch.get_branch("no_care")
                        branch.set_input("care_hours", period, [0])
                    return branch.calculate("new_state_pension", period)

            self.update_variable(state_pension_type)
            self.add_variable(pension_without_care)

    sim = reformed_pension(TypeFromCareHours)
    sim.set_input("care_hours", D, [1])
    assert sim.calculate(ADDITIONAL, D)[0] == 8320
    target = sim.get_branch("no_care") if route == "branch" else sim
    assert target.calculate("pension_without_care", D)[0] == 8320
    assert sim.calculate(ADDITIONAL, D)[0] == 8320


def test_fitted_type_write_during_calculation():
    class UpdateFit(Reform):
        def apply(self):
            class revised_additional(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Additional pension after a change of fitted type"

                def formula(person, period, parameters):
                    assert person(ADDITIONAL, period)[0] == 5200
                    person.simulation.set_input(FITTED, period, ["NEW"])
                    return person(ADDITIONAL, period)

            self.add_variable(revised_additional)

    sim = Simulation(situation=household(), reform=UpdateFit)
    assert sim.calculate("revised_additional", D)[0] == 0
    assert sim.calculate(BASIC, D)[0] == 5200


def stored_basic(pair=True, reform=None):
    data = household() if pair else situation(75, "BASIC", 100, D)
    data["people"]["person"]["care_hours"] = {D: 1}
    sim = Simulation(situation=data, reform=reform)
    sim.get_holder(BASIC).put_in_cache(np.array([3000], dtype=np.float32), period(D))
    assert sim.calculate("state_pension", D)[0] == 3000
    if pair:
        sim.reset_calculations()
    assert sim.calculate(BASIC, D)[0] == 3000
    return sim


@pytest.mark.parametrize("pair", [True, False])
def test_deletion_preserves_reset_override(pair):
    sim = stored_basic(pair)
    sim.delete_arrays("care_hours", D)
    assert sim.calculate(BASIC, D)[0] == 3000
    assert sim.calculate(ADDITIONAL, D)[0] == 0


@pytest.mark.parametrize("clone", [False, True])
def test_branch_write_preserves_other_year_override(clone):
    class LaterBasic(Reform):
        def apply(self):
            class earlier_basic(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Basic pension before a later override"

                def formula(person, period, parameters):
                    branch = person.simulation.get_branch("later")
                    branch.set_input(BASIC, 2025, [8000])
                    if clone:
                        branch = branch.clone()
                    assert branch.calculate(BASIC, 2025)[0] == 8000
                    return branch.calculate(BASIC, period)

            self.add_variable(earlier_basic)

    assert stored_basic(reform=LaterBasic).calculate("earlier_basic", D)[0] == 3000


def two_people(year=D):
    data = household(160, year)
    data["people"]["other"] = household(160, year)["people"]["person"]
    for entity in ("benunit", "household"):
        data[entity + "s"][entity]["members"].append("other")
    return data


def test_axis_ids_cannot_move_an_omission():
    data = two_people()
    data["people"] = {
        "p": household()["people"]["person"],
        "p1": situation(75, "BASIC", 0, D)["people"]["person"],
    }
    for entity in ("benunit", "household"):
        data[entity + "s"][entity]["members"] = ["p", "p1"]
    data["axes"] = [
        [dict(name="employment_income", min=0, max=10000, count=11, period=D)]
    ]
    sim = Simulation(situation=data)
    with household_subset(sim, "last", np.arange(22) == 20) as subset:
        assert subset.simulation.persons.count == 2
        np.testing.assert_array_equal(
            subset.simulation.calculate(ADDITIONAL, D), [5200, 0]
        )
    np.testing.assert_array_equal(sim.calculate(ADDITIONAL, D), [5200, 0] * 11)


def test_annual_share_overwrites_partial_month():
    data = two_people()
    data["people"]["person"][SHARE] = {"2024-01": 0, D: 0}
    sim = Simulation(situation=data)
    np.testing.assert_array_equal(sim.calculate(ADDITIONAL, D), [8320, 8320])


def test_multiyear_months_keep_omission_in_second_year():
    data = two_people(2025)
    data["people"]["person"][SHARE] = {"month:2024-01:24": 0}
    del data["people"]["other"][SHARE]
    with pytest.raises(ValueError, match=rf"{SHARE} .*2025 .*row 1"):
        sim = Simulation(situation=data)
        sim.calculate(ADDITIONAL, 2025)


def retained_snapshot(abolished):
    weekly = 160 if abolished else 114.75
    inputs = split(160) if abolished else {SHARE: 0.5, ADDON: 30}
    inputs["attends_private_school"] = False
    data = year_dataset([pensioner(75, weekly)], D, person_inputs=inputs)
    source = InMemoryCore(core_arrays(data))
    source.years = [D]
    sim = Simulation(dataset=source)
    if abolished:
        sim.apply_reform(abolish(FITTED))
    return sim


@pytest.mark.parametrize("abolished", [False, True])
def test_household_extract_omits_incomplete_split(abolished):
    sim = retained_snapshot(abolished)
    extract = filter_dataset(sim, 0, D)
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        reloaded = Microsimulation(dataset=UKMultiYearDataset(datasets=[extract]))
        assert reloaded.calculate(BASIC, D)[0] == (8320 if abolished else 5967)
        assert reloaded.calculate(ADDITIONAL, D)[0] == 0
    assert {SHARE, ADDON, FITTED}.isdisjoint(extract.person)


def test_household_extract_imputes_attendance_after_deleting_one_amount():
    data = year_dataset([pensioner(75, 160)], D, person_inputs=split(160))
    sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[data]))
    sim.delete_arrays(ADDON, D)
    extract = filter_dataset(sim, 0, D)
    assert "attends_private_school" in extract.person
    assert {SHARE, ADDON, FITTED}.isdisjoint(extract.person)
    with pytest.raises(ValueError, match=ADDON):
        sim.calculate(ADDITIONAL, D)


@pytest.mark.parametrize("abolished", [False, True])
@pytest.mark.parametrize("single", [False, True])
def test_snapshot_save_omits_incomplete_split(abolished, single, tmp_path):
    sim = retained_snapshot(abolished)
    snapshot = sim.dataset[D] if single else sim.dataset
    # Inspect what would be written, without creating a file.
    with patch("pandas.HDFStore") as store:
        put = store.return_value.__enter__.return_value.put
        put.side_effect = StopIteration
        with pytest.raises(StopIteration):
            snapshot.save(tmp_path / "unused")
        key, table = put.call_args.args
    assert key == ("person" if single else "person/2024")
    assert {SHARE, ADDON, FITTED}.isdisjoint(table)
    assert {SHARE, ADDON} <= set(sim.dataset[D].person)


def test_empty_split_with_stored_basic_does_not_warn():
    data = household()
    data["people"]["person"].update(
        {ADDON: {D: 0}, FITTED: {D: "NOT_SUPPLIED"}, BASIC: {D: 5200}}
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", StatePensionSplitIgnoredWarning)
        sim = Simulation(situation=data)
        assert sim.calculate("state_pension", D)[0] == 5200
        assert sim.calculate(ADDITIONAL, D)[0] == 0

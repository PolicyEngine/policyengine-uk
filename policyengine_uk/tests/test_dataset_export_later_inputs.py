"""``UKSingleYearDataset.from_simulation`` keeps inputs set after the build (#3242).

``simulation.input_variables`` names the inputs a simulation was built with. An
input that a caller sets later changes the simulation's results, so an exported
dataset needs its column to give the same results on reload. The export adds a
column only where the value for the exported year comes from a supplied input:
not for one deleted again, one that does not reach the year, or a value the
model stored itself (``set_model_value``).
"""

import warnings

import numpy as np
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_state_pension_components import calculate, year_dataset
from policyengine_uk.utils.state_pension import SPLIT_INPUTS
from policyengine_uk.utils.supplied_inputs import set_model_value

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
# A person input with no formula and no index, which Core carries forward flat,
# and a benefit unit variable with a formula.
INPUT = "hours_worked"
FORMULA = "child_benefit"
MONTHLY = "electricity_consumption_kwh"


def simulation(age=40, weekly=0, year=YEAR):
    """Two people of ``age``, each in a household of their own."""
    person = {"age": age, "male": True, "months": 3, "weekly": weekly}
    sim = Microsimulation(dataset=year_dataset([person] * 2, year))
    # None of these arrives with the build, so each test sets a later input.
    assert not {INPUT, FORMULA, MONTHLY} & set(sim.input_variables)
    return sim


def export(sim, year=YEAR):
    return UKSingleYearDataset.from_simulation(sim, year)


def columns(dataset):
    return [
        name
        for table in (dataset.person, dataset.benunit, dataset.household)
        for name in table
    ]


def reload(dataset, path):
    """The simulation a saved copy of ``dataset`` builds."""
    dataset.save(str(path))
    return Microsimulation(dataset=UKSingleYearDataset(str(path)))


def test_later_category_d_award_survives_an_export_a_save_and_a_reload(tmp_path):
    # #3242's example. Both men report £100.25 a week, £5,213 a year. The first
    # is then assessed: £2,600 basic and £1,040 additional pension, a balance up
    # to the £110.75 weekly Category D rate of £3,159, and the £13 age addition.
    sim = simulation(age=82, weekly=100.25, year=2026)
    for name, value in {
        "state_pension_use_assessed_category_d": True,
        "category_d_state_pension_assessed_conditions_met": True,
        "category_d_state_pension_assessed_basic": 2_600,
        "category_d_state_pension_assessed_additional": 1_040,
    }.items():
        assert name not in sim.input_variables
        sim.set_input(name, 2026, np.array([value, 0]))
    expected = pytest.approx([6_812, 5_213], abs=0.01)
    assert calculate(sim, "state_pension", 2026) == expected
    reloaded = reload(export(sim, 2026), tmp_path / "later.h5")
    assert calculate(reloaded, "state_pension", 2026) == expected


def test_later_inputs_of_each_entity_survive_a_save_and_a_reload(tmp_path):
    inputs = {
        INPUT: [1_000, 0],
        FORMULA: [500, 0],
        "accommodation_type": ["HOUSE_DETACHED", "FLAT"],
    }
    sim = simulation()
    for name, value in inputs.items():
        assert name not in sim.input_variables
        sim.set_input(name, YEAR, value)
    exported = export(sim)
    assert exported.person[INPUT].tolist() == inputs[INPUT]
    assert exported.benunit[FORMULA].tolist() == inputs[FORMULA]
    assert (
        exported.household["accommodation_type"].tolist()
        == inputs["accommodation_type"]
    )
    reloaded = reload(exported, tmp_path / "entities.h5")
    for name in (*inputs, "household_net_income"):
        assert (
            calculate(reloaded, name, YEAR).tolist()
            == calculate(sim, name, YEAR).tolist()
        )


def test_a_later_total_replaces_the_amount_moved_out_of_it_at_the_build(tmp_path):
    # The build moves employment income to employment_income_before_lsr, so both
    # columns are exported. The reload moves the later one again.
    sim = simulation()
    before = calculate(sim, "income_tax", YEAR)
    sim.set_input("employment_income", YEAR, [40_000, 60_000])
    # (£40,000 - £12,570) at 20%; £37,700 at 20% and £9,730 at 40%.
    expected = pytest.approx([5_486, 11_432], abs=0.01)
    assert before.tolist() == [0, 0]
    assert calculate(sim, "income_tax", YEAR) == expected
    reloaded = reload(export(sim), tmp_path / "earnings.h5")
    assert calculate(reloaded, "employment_income", YEAR).tolist() == [40_000, 60_000]
    assert calculate(reloaded, "income_tax", YEAR) == expected


def test_an_unedited_simulation_exports_the_columns_it_was_built_with():
    sim = simulation()
    built = [name for name in sim.input_variables if name not in SPLIT_INPUTS]
    entity = {name: sim.tax_benefit_system.variables[name].entity.key for name in built}
    for year in (YEAR, 2027):
        # Reading results stores calculated values, which are not inputs.
        calculate(sim, "household_net_income", year)
        exported = export(sim, year)
        for table in ("person", "benunit", "household"):
            assert list(getattr(exported, table)) == [
                name for name in built if entity[name] == table
            ]
    # The build stores the Universal Credit health element itself for 2026-27 on.
    assert "uc_LCWRA_element" in built
    before = list(export(sim).person)
    sim.set_input(INPUT, YEAR, [1_000, 0])
    assert list(export(sim).person) == [*before, INPUT]


def test_an_input_reaches_the_exports_of_its_own_branch_and_those_below():
    parent = simulation()
    parent.set_input(INPUT, YEAR, [1_000, 0])
    branch = parent.get_branch("edited")
    branch.set_input(FORMULA, YEAR, [500, 0])
    exported = export(branch)
    assert exported.person[INPUT].tolist() == [1_000, 0]
    assert exported.benunit[FORMULA].tolist() == [500, 0]
    exported = export(parent)
    assert exported.person[INPUT].tolist() == [1_000, 0]
    assert FORMULA not in exported.benunit


@pytest.mark.parametrize("name", [INPUT, FORMULA])
def test_an_input_deleted_again_adds_no_column(name):
    sim = simulation()
    before = columns(export(sim))
    sim.set_input(name, YEAR, [500, 0])
    assert name in columns(export(sim))
    sim.delete_arrays(name, YEAR)
    calculate(sim, name, YEAR)
    assert columns(export(sim)) == before


@pytest.mark.parametrize(
    "name,years", [(INPUT, {2027, 2028}), (FORMULA, {2027})], ids=["carried", "formula"]
)
def test_an_input_for_another_year_is_exported_only_where_it_is_read(name, years):
    # Core carries the hours into 2028. It runs the Child Benefit formula there,
    # and a column of its result would fix it against a later reform.
    sim = simulation()
    sim.set_input(name, 2027, [500, 0])
    for year in (YEAR, 2026, 2027, 2028):
        exported = export(sim, year)
        assert (name in columns(exported)) == (year in years)
        if year in years:
            table = exported.person if name == INPUT else exported.benunit
            assert table[name].tolist() == [500, 0]


def test_a_year_written_as_twelve_months_is_exported():
    sim = simulation()
    sim.set_input(INPUT, f"month:{YEAR}-01:12", [1_000, 0])
    assert calculate(sim, INPUT, YEAR).tolist() == [1_000, 0]
    assert export(sim).person[INPUT].tolist() == [1_000, 0]


def test_a_value_the_model_stored_adds_no_column_until_a_caller_sets_it():
    sim = simulation()
    before = columns(export(sim))
    set_model_value(sim, FORMULA, YEAR, np.array([500, 0]))
    assert calculate(sim, FORMULA, YEAR).tolist() == [500, 0]
    assert columns(export(sim)) == before
    sim.set_input(FORMULA, YEAR, [500, 0])
    assert export(sim).benunit[FORMULA].tolist() == [500, 0]


def test_a_later_monthly_input_is_left_out_with_a_warning():
    sim = simulation()
    sim.set_input(MONTHLY, f"{YEAR}-06", [250, 0])
    with pytest.warns(UserWarning, match=MONTHLY):
        assert MONTHLY not in columns(export(sim))
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message=".*set by month")
        export(sim, 2026)


def test_the_frame_and_dictionary_exports_treat_later_inputs_as_those_of_a_build():
    # Neither reads the names of the build. The dictionary, which is Core's,
    # leaves out a formula variable's input however it arrived.
    inputs = {INPUT: [1_000, 0], FORMULA: [500, 0]}
    later = simulation()
    data = year_dataset([{"age": 40, "male": True, "months": 3, "weekly": 0}] * 2, YEAR)
    data.person = data.person.assign(**{INPUT: inputs[INPUT]})
    data.benunit = data.benunit.assign(**{FORMULA: inputs[FORMULA]})
    built = Microsimulation(dataset=data)
    for name, value in inputs.items():
        later.set_input(name, YEAR, value)
        assert name in built.input_variables
    for sim in (later, built):
        frame = sim.to_input_dataframe()
        for name, value in inputs.items():
            assert frame[f"{name}__{YEAR}"].tolist() == value
    recorded = [sim.to_input_dict() for sim in (later, built)]
    assert recorded[0][INPUT][str(YEAR)] == inputs[INPUT]
    for name in inputs:
        of_later, of_built = (each.get(name, {}).get(str(YEAR)) for each in recorded)
        assert of_later == of_built

"""``UKSingleYearDataset.from_simulation`` keeps inputs set after the build (#3242).

``simulation.input_variables`` names the inputs a simulation was built with. An
input that a caller sets later changes the simulation's results, so an exported
dataset needs its column to give the same results on reload. The export adds a
column only for an input supplied for the exported year itself: not for one
deleted again, or a value the model stored itself (``set_model_value``). Many
formulas ask whether an input was supplied for exactly the year, so writing an
earlier year's value as this year's would change results. The export names each
such input in a warning instead.
"""

import re
import warnings
from pathlib import Path

import numpy as np
import pytest

from policyengine_core.reforms import Reform

import policyengine_uk
from policyengine_uk import Microsimulation, Scenario
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.dataset_schema import InputLeftOutWarning
from policyengine_uk.scenarios import universal_credit_july_2025_reform
from policyengine_uk.tests.test_state_pension_components import calculate, year_dataset
from policyengine_uk.utils.state_pension import SPLIT_INPUTS
from policyengine_uk.utils.supplied_inputs import (
    READS_EARLIER_INPUTS,
    SUPPLIED_INPUT_VARIABLES,
    set_model_value,
)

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


def test_a_later_total_reloads_as_one_supplied_at_the_build_would():
    # From April 2029 the salary sacrifice cap lowers all employment income. A
    # total set later stands as given, but a build lowers the one it moves.
    earnings = [50_000, 20_000]
    sim = simulation(year=2030)
    sim.set_input("employment_income", 2030, earnings)
    assert calculate(sim, "employment_income", 2030).tolist() == earnings
    data = year_dataset([{"age": 40, "male": True, "months": 3, "weekly": 0}] * 2, 2030)
    data.person = data.person.assign(employment_income=earnings)
    built = Microsimulation(dataset=data)
    reloaded = Microsimulation(dataset=export(sim, 2030))
    np.testing.assert_allclose(
        calculate(reloaded, "employment_income", 2030),
        calculate(built, "employment_income", 2030),
    )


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
    # The build stores which benefit units are new claimants of the Universal
    # Credit health element for 2026-27 on, and calculates no element.
    assert "uc_receives_new_claimant_health_element" in built
    assert "uc_LCWRA_element" not in built
    before = list(export(sim).person)
    sim.set_input(INPUT, YEAR, [1_000, 0])
    assert list(export(sim).person) == [*before, INPUT]


def test_new_claimants_drawn_after_the_build_are_exported():
    # Switched off for the build, the rebalancing draws nobody until a scenario
    # applies it. Without the column a reload would draw them again.
    status = "uc_receives_new_claimant_health_element"
    active = "gov.dwp.universal_credit.rebalancing.active"
    person = {"age": 40, "male": True, "months": 3, "weekly": 0}
    sim = Microsimulation(
        dataset=year_dataset([person] * 2, 2026),
        reform={active: {"2026-01-01.2032-12-31": False}},
    )
    assert status not in sim.input_variables
    Scenario(parameter_changes={active: True}).apply(sim)
    universal_credit_july_2025_reform.apply(sim)
    drawn = calculate(sim, status, 2026).tolist()
    assert export(sim, 2026).benunit[status].tolist() == drawn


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


def left_out(sim, year):
    """The inputs the export's warning names, with the periods it gives."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        export(sim, year)
    messages = [
        str(each.message)
        for each in caught
        if issubclass(each.category, InputLeftOutWarning)
    ]
    assert len(messages) < 2
    return dict(re.findall(r"(\w+) \(([^)]+)\)", messages[0])) if messages else {}


# An input for 2025, with no input for 2026. The simulation carries most into
# 2026, through Core or the variable's own formula; it ignores Child Benefit's.
EARLIER = {
    INPUT: [1_000, 0],
    FORMULA: [500, 0],
    "brma": ["GREATER_GLASGOW", "CARDIFF"],
    "bus_in_london_trips": [100, 0],
    "cash_isa": [1_000, 0],
    "council_tax_reduction_liable_person": [True, False],
    "current_education": ["UPPER_SECONDARY", "TERTIARY"],
    "ni_class_4_losses_brought_forward": [1_000, 0],
    "pip_dl_category": ["ENHANCED", "NONE"],
    "pip_m_category": ["STANDARD", "NONE"],
    "trading_loss": [10_000, 0],
}


@pytest.mark.parametrize("name", EARLIER)
def test_an_input_for_an_earlier_year_is_left_out_with_a_warning(name):
    sim = simulation()
    sim.set_input(name, YEAR, EARLIER[name])
    assert name in columns(export(sim, YEAR))
    assert left_out(sim, YEAR) == {}
    with pytest.warns(InputLeftOutWarning, match=rf"{name} \({YEAR}\)"):
        exported = export(sim, 2026)
    assert name not in columns(exported)
    # An input for the year itself is exported, whatever came before.
    sim.set_input(name, 2026, EARLIER[name])
    assert name in columns(export(sim, 2026))
    expected = {name: str(YEAR)} if name in READS_EARLIER_INPUTS else {}
    assert left_out(sim, 2026) == expected


def test_an_input_for_a_later_year_adds_no_column_and_no_warning():
    sim = simulation()
    sim.set_input(INPUT, 2027, [500, 0])
    assert left_out(sim, 2026) == {}
    assert INPUT not in columns(export(sim, 2026))


def test_an_earlier_pension_report_is_not_exported_as_a_later_years():
    # The model uprates the 2025 report with the full rate. A 2026 dataset
    # holding the 2025 amount would pay it unchanged in 2026.
    person = {"age": 70, "male": True, "months": 3, "weekly": 0}
    data = year_dataset([person], YEAR)
    data.person = data.person.drop(columns="state_pension_reported")
    sim = Microsimulation(dataset=data)
    sim.set_input("state_pension_reported", YEAR, [52 * 230.25])
    assert calculate(sim, "state_pension", 2026)[0] == pytest.approx(
        52 * 241.30, abs=0.05
    )
    assert left_out(sim, 2026) == {"state_pension_reported": str(YEAR)}
    assert "state_pension_reported" not in columns(export(sim, 2026))


def test_a_one_year_trading_loss_is_not_relieved_again_in_class_4():
    # The £10,000 loss comes off 2025's £30,000 profit and is used up, so 2026's
    # Class 4 is what it would be with no loss.
    sim, no_loss = simulation(), simulation()
    for each in (sim, no_loss):
        for year in (YEAR, 2026):
            each.set_input("self_employment_income", year, [30_000, 0])
    sim.set_input("trading_loss", YEAR, [10_000, 0])
    charge = "ni_class_4_main"
    assert calculate(sim, charge, YEAR)[0] < calculate(no_loss, charge, YEAR)[0]
    expected = calculate(no_loss, charge, 2026).tolist()
    assert expected[0] > 0
    assert calculate(sim, charge, 2026).tolist() == expected
    assert left_out(sim, 2026) == {"trading_loss": str(YEAR)}
    reloaded = Microsimulation(dataset=export(sim, 2026))
    assert calculate(reloaded, charge, 2026).tolist() == expected


def test_an_earlier_education_does_not_outrank_this_years_higher_education():
    name = "maintenance_loan_in_higher_education"
    sim = simulation(age=18)
    sim.set_input("current_education", YEAR, ["UPPER_SECONDARY"] * 2)
    sim.set_input("in_HE", 2026, [True, False])
    assert calculate(sim, name, 2026)[0]
    assert left_out(sim, 2026) == {"current_education": str(YEAR)}
    reloaded = Microsimulation(dataset=export(sim, 2026))
    assert calculate(reloaded, name, 2026)[0]


def test_the_export_names_earlier_inputs_that_a_result_builds_on():
    # £20,000 of the 2025 loss is brought forward against 2026 profits, and each
    # person's PIP award comes from the year that assessed them.
    sim = simulation()
    for year in (YEAR, 2026):
        sim.set_input("self_employment_income", year, [30_000, 0])
    sim.set_input("trading_loss", YEAR, [50_000, 0])
    sim.set_input("trading_loss", 2026, [0, 0])
    sim.set_input("pip_dl_points", YEAR, [12, -1])
    sim.set_input("pip_dl_points", 2026, [-1, 12])
    assert calculate(sim, "ni_class_4_main", 2026)[0] == 0
    assert calculate(sim, "pip_dl_category", 2026).tolist() == ["ENHANCED"] * 2
    assert left_out(sim, 2026) == {
        "trading_loss": str(YEAR),
        "pip_dl_points": str(YEAR),
    }
    exported = export(sim, 2026)
    assert exported.person["trading_loss"].tolist() == [0, 0]
    assert exported.person["pip_dl_points"].tolist() == [-1, 12]


def test_every_reader_of_earlier_supplied_inputs_is_known():
    # A formula that reads a variable's inputs for earlier years can need an
    # entry in READS_EARLIER_INPUTS. If this fails for a new reader, add the
    # variables whose earlier inputs it reads although the year has its own, and
    # then the file here.
    known = {
        # The PIP categories, from points.
        "utils/pip.py",
        # A year with its own input never runs these variables' formulas.
        "variables/household/demographic/current_education.py",
        # Class 4 losses brought forward, likewise.
        "utils/class_4_losses.py",
        "variables/input/uc_young_adult_housing_costs_excluded.py",
        # Earlier study.
        "variables/gov/dfe/maintenance_loans/maintenance_loan_in_higher_education.py",
        # The STANDARD mobility categories that keep a car's previous charge.
        "variables/gov/dft/vehicle_excise_duty/car_vehicle_excise_duty.py",
        # Only for data with no years of their own.
        "utils/trading_allowance.py",
        # Each year's own entries.
        "utils/entered_couples.py",
        # Only whether a family's savings total was entered for the year itself.
        "variables/gov/dwp/housing_benefit/housing_benefit_assessable_capital.py",
        # Who has an entry of full-time study, this year's or the latest before.
        "variables/gov/local_authorities/council_tax_reduction/"
        "council_tax_reduction_joint_liability_share.py",
        # A pregnancy, only for a year without an entry of its own. Adoptions and
        # foster placements of any earlier year.
        "utils/uc_work_related_requirements.py",
        # The latest State Pension report of each person, where a year has one for
        # somebody else only.
        "utils/state_pension.py",
    }
    root = Path(policyengine_uk.__file__).parent
    readers = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*.py")
        if "tests" not in path.relative_to(root).parts
        and re.search(r"supplied_input_period(s)?\(", path.read_text(encoding="utf-8"))
    }
    assert readers - {"utils/supplied_inputs.py"} == known
    assert READS_EARLIER_INPUTS <= SUPPLIED_INPUT_VARIABLES


@pytest.mark.parametrize("name", [INPUT, FORMULA])
def test_an_input_a_reform_neutralized_adds_no_column_of_defaults(name):
    class Neutralize(Reform):
        def apply(self):
            self.neutralize_variable(name)

    sim = simulation()
    sim.set_input(name, YEAR, [500, 0])
    assert name in columns(export(sim))
    sim.apply_reform(Neutralize)
    assert calculate(sim, name, YEAR).tolist() == [0, 0]
    assert name not in columns(export(sim))
    assert left_out(sim, 2026) == {}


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


def test_a_monthly_input_is_left_out_with_a_warning_from_its_year_on():
    sim = simulation()
    sim.set_input(MONTHLY, "2026-06", [250, 0])
    assert left_out(sim, YEAR) == {}
    for year in (2026, 2027):
        assert left_out(sim, year) == {MONTHLY: "2026-06"}
        assert MONTHLY not in columns(export(sim, year))
    for month in ("07", "08", "09"):
        sim.set_input(MONTHLY, f"2026-{month}", [250, 0])
    assert left_out(sim, 2026) == {MONTHLY: "2026-06 to 2026-09"}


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

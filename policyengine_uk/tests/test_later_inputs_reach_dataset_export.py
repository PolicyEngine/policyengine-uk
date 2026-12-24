"""Inputs set on a built simulation reach its single-year dataset (#3242).

``UKSingleYearDataset.from_simulation`` lists the inputs the simulation was
built with, then those set since that give a value for the exported year.
"""

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.supplied_inputs import set_model_value

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2025
BLIND = "blind_persons_allowance"
HOURS = "hours_worked"
TABLES = ("person", "benunit", "household")


def employee(age=40):
    """A single employee in London with £30,000 a year."""
    return Simulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_benunit_id": [1],
                    "person_household_id": [1],
                    "age": [age],
                    "employment_income": [30_000.0],
                }
            ),
            benunit=pd.DataFrame({"benunit_id": [1]}),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "region": ["LONDON"],
                    "tenure_type": ["OWNED_OUTRIGHT"],
                    "rent": [0.0],
                    "council_tax": [0.0],
                }
            ),
            fiscal_year=YEAR,
        )
    )


def export(simulation, year=YEAR):
    return UKSingleYearDataset.from_simulation(simulation, fiscal_year=year)


def columns(simulation, year=YEAR):
    exported = export(simulation, year)
    return {table: list(getattr(exported, table).columns) for table in TABLES}


def income_tax(simulation):
    return simulation.calculate("income_tax", YEAR).tolist()


def test_an_input_set_later_survives_an_export_a_save_and_a_reload(tmp_path):
    # 2025-26: personal allowance £12,570, Blind Person's Allowance £3,130
    # (ITA 2007 ss. 35 and 38), basic rate 20%.
    simulation = employee()
    assert income_tax(simulation) == pytest.approx([(30_000 - 12_570) * 0.2])
    simulation.set_input(BLIND, YEAR, [3_130])
    after = pytest.approx([(30_000 - 12_570 - 3_130) * 0.2])
    assert income_tax(simulation) == after

    exported = export(simulation)
    assert exported.person[BLIND].tolist() == [3_130]
    path = str(tmp_path / "later.h5")
    exported.save(path)
    for dataset in (exported, UKSingleYearDataset(path)):
        assert income_tax(Simulation(dataset=dataset)) == after


def test_earnings_set_later_replace_the_original_earnings_on_reload():
    # The simulation keeps the £30,000 as employment_income_before_lsr. On
    # reload, employment_income moves there, over the original amount.
    simulation = employee()
    simulation.set_input("employment_income", YEAR, [40_000])
    exported = export(simulation)
    assert exported.person["employment_income"].tolist() == [40_000]
    reloaded = Simulation(dataset=exported)
    assert income_tax(reloaded) == pytest.approx([(40_000 - 12_570) * 0.2])


def test_a_simulation_nobody_edited_exports_only_its_own_inputs_in_order():
    simulation = employee()
    variables = simulation.tax_benefit_system.variables
    first = export(simulation)
    for table in TABLES:
        assert list(getattr(first, table).columns) == [
            name
            for name in simulation.input_variables
            if variables[name].entity.key == table
        ]
    simulation.calculate("household_net_income", YEAR)
    second = export(simulation)
    for table in TABLES:
        pd.testing.assert_frame_equal(getattr(second, table), getattr(first, table))


def test_later_inputs_follow_the_original_columns():
    simulation = employee()
    before = columns(simulation)
    simulation.set_input(HOURS, YEAR, [1_000])
    simulation.set_input(BLIND, YEAR, [3_130])
    assert columns(simulation) == {
        **before,
        "person": before["person"] + [BLIND, HOURS],
    }


def test_a_deleted_input_is_not_exported():
    simulation = employee()
    before = columns(simulation)
    simulation.set_input(BLIND, YEAR, [3_130])
    simulation.delete_arrays(BLIND, YEAR)
    assert columns(simulation) == before


def test_a_branch_exports_its_own_inputs_and_its_parents():
    parent = employee()
    before = columns(parent)["person"]
    parent.set_input(BLIND, YEAR, [3_130])
    child = parent.get_branch("child")
    sibling = parent.get_branch("sibling")
    child.set_input(HOURS, YEAR, [1_000])
    assert columns(child)["person"] == before + [BLIND, HOURS]
    assert columns(sibling)["person"] == before + [BLIND]
    assert columns(parent)["person"] == before + [BLIND]


def test_a_value_the_model_stored_is_exported_only_once_a_caller_sets_it():
    simulation = employee()
    before = columns(simulation)
    set_model_value(simulation, "adjusted_net_income", YEAR, [123.0])
    assert columns(simulation) == before
    simulation.set_input("adjusted_net_income", YEAR, [123.0])
    assert export(simulation).person["adjusted_net_income"].tolist() == [123]


def test_an_input_is_exported_for_its_year_and_later_years_it_carries_to():
    simulation = employee()
    simulation.set_input(HOURS, 2026, [1_000])
    assert HOURS not in export(simulation, 2025).person
    for year in (2026, 2027):
        assert export(simulation, year).person[HOURS].tolist() == [1_000]


def test_a_later_year_leaves_out_an_override_its_formula_does_not_read():
    # With no children, the 2026 Child Benefit is calculated as nil. It must
    # not become a supplied amount.
    simulation = employee()
    simulation.set_input("child_benefit", 2025, [500])
    assert export(simulation, 2025).benunit["child_benefit"].tolist() == [500]
    assert "child_benefit" not in export(simulation, 2026).benunit


def test_a_later_year_keeps_an_input_its_formula_carries():
    # Without the input, the formula puts someone aged 40 out of education.
    simulation = employee()
    simulation.set_input("current_education", 2025, ["TERTIARY"])
    exported = export(simulation, 2026)
    assert exported.person["current_education"].tolist() == ["TERTIARY"]


def test_a_later_year_keeps_an_input_that_equals_the_formulas_default():
    # The formula puts anyone aged 19 in tertiary education, so the value alone
    # does not show the input. Only supplied enrolment counts as evidence of
    # higher education for a maintenance loan.
    simulation = employee(age=19)
    simulation.set_input("current_education", 2025, ["TERTIARY"])
    exported = export(simulation, 2026)
    assert exported.person["current_education"].tolist() == ["TERTIARY"]
    for each in (simulation, Simulation(dataset=exported)):
        assert each.calculate("maintenance_loan_in_higher_education", 2026).all()


def test_a_whole_year_input_of_a_monthly_variable_survives():
    # With no rule for sharing it out, the input is each month's value.
    simulation = employee()
    simulation.set_input("electricity_consumption_kwh", YEAR, [250])
    exported = export(simulation)
    assert exported.household["electricity_consumption_kwh"].tolist() == [250]
    for each in (simulation, Simulation(dataset=exported)):
        monthly = each.calculate("electricity_consumption_kwh", "2025-06")
        assert monthly.tolist() == [250]


def test_an_input_for_a_month_stays_in_the_input_frame_only():
    simulation = employee()
    before = columns(simulation)
    simulation.set_input("electricity_consumption_kwh", "2025-06", [250])
    assert columns(simulation) == before
    frame = simulation.to_input_dataframe()
    assert frame["electricity_consumption_kwh__2025-06"].tolist() == [250]

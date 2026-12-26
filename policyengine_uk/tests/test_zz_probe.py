"""Throwaway probe, not for merging."""
import pandas as pd
import pytest

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset, economic_assumptions
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system
from policyengine_uk.tests import test_year_specific_inputs_uprating as ys

K = "is_in_plan_2_course_period"
YEARS = range(2025, 2032)


def data(flag):
    person = dict(
        person_id=[1, 2],
        person_benunit_id=[1, 2],
        person_household_id=[1, 2],
        age=[22, 22],
        employment_income=[20_000.0, 20_000.0],
        student_loan_plan=["PLAN_2", "PLAN_2"],
    )
    if flag:
        person[K] = [True, False]
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            dict(
                household_id=[1, 2],
                household_weight=[1.0, 1.0],
                region=["LONDON"] * 2,
                tenure_type=["RENT_PRIVATELY"] * 2,
                rent=[12_000.0] * 2,
                council_tax=[1_800.0] * 2,
            )
        ),
        fiscal_year=2025,
    )


def table(flag):
    sim = Simulation(dataset=data(flag))
    return {
        y: [round(100 * float(x), 4) for x in sim.calculate("student_loan_interest_rate", y)]
        for y in YEARS
    }


def test_print_dataset():
    lines = [f"ZZ no column {table(False)}", f"ZZ with column {table(True)}"]
    lines.append(f"ZZ is_input_variable {system.variables[K].is_input_variable()}")
    raise AssertionError("\n" + "\n".join(lines))


def test_print_dataset_with_the_name_listed(monkeypatch):
    names = economic_assumptions.YEAR_SPECIFIC_INPUTS | {K}
    monkeypatch.setattr(economic_assumptions, "YEAR_SPECIFIC_INPUTS", names)
    raise AssertionError(f"\nZZ LISTED {table(True)}")


@pytest.mark.parametrize("reset", [False, True])
@pytest.mark.parametrize("later", [7_000.0, None])
def test_listed_contract(monkeypatch, reset, later):
    names = economic_assumptions.YEAR_SPECIFIC_INPUTS | {K}
    monkeypatch.setattr(economic_assumptions, "YEAR_SPECIFIC_INPUTS", names)
    ys.test_uprating_preserves_each_years_input(K, reset, later)
    ys.test_extension_keeps_input_only_in_the_first_year(K)


def test_print_situations():
    lines = []
    cases = [(2015, 25_000), (2025, 49_130), (2025, 20_000), (2025, 25_000), (2025, 0), (2026, 20_000), (2026, 43_480.70), (2016, 41_000), (2018, 45_000), (2026, 40_000), (2015, 60_000), (2023, 0), (2024, 0), (2030, 54_465)]
    for y, pay in cases:
        out = []
        for flag in (True, False):
            people = {"p": {"age": {y: 22}, "student_loan_plan": {y: "PLAN_2"}, "employment_income": {y: pay}, K: {y: flag}}}
            g = {"g": {"members": ["p"]}}
            s = Simulation(situation={"people": people, "benunits": g, "households": g})
            out.append(round(100 * float(s.calculate("student_loan_interest_rate", y)[0]), 6))
        lines.append(f"ZZ {y} {pay}: {out}")
    raise AssertionError("\n" + "\n".join(lines))

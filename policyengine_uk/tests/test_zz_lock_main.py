"""Throwaway: figures on main and on the fix. Not for the pull request."""

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_state_pension_components import year_dataset

TL = "gov.dwp.state_pension.triple_lock"


def test_print():
    lines = []
    people = [
        {"age": 70, "male": True, "months": 3, "weekly": 250},
        {"age": 90, "male": True, "months": 3, "weekly": 150},
        {"age": 90, "male": True, "months": 3, "weekly": 0},
        {"age": 90, "male": True, "months": 3, "weekly": 400},
    ]
    for start in (2028, 2032, 2035):
        sim = Microsimulation(dataset=year_dataset(people, start))
        for y in range(start, start + 6):
            lines.append((start, y, [round(float(v), 2) for v in sim.calculate("state_pension", y).values]))
    for key, changes in {
        "outturn -1 in 2030": {f"{TL}.outturn": {"2030": -1}},
        "outturn -1 in 2028": {f"{TL}.outturn": {"2028": -1}},
        "minimum only, -1": {
            f"{TL}.minimum_rate": {"year:2030-01-01:100": -1},
            f"{TL}.include_earnings": {"year:2030-01-01:100": False},
            f"{TL}.include_inflation": {"year:2030-01-01:100": False},
        },
        "outturn -0.999 in 2030": {f"{TL}.outturn": {"2030": -0.999}},
    }.items():
        try:
            sim = Simulation(
                situation={"people": {"a": {"age": {2026: 70}}}},
                scenario=Scenario(parameter_changes=changes, applied_before_data_load=True),
            )
            p = sim.tax_benefit_system.parameters.gov.dwp.state_pension.new_state_pension.amount
            lines.append((key, [round(p(f"{y}-06-01"), 4) for y in range(2027, 2035)]))
        except Exception as error:
            lines.append((key, type(error).__name__, str(error)[:150]))
    raise AssertionError("figures\n" + "\n".join(map(str, lines)))

"""Diagnostic, red on purpose: names the callers of each evaluation of the tax in a comparison."""
import traceback
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_council_tax_reduction_tax_relief_branches import BRANCH, DEDUCTION, TAX, VARIABLE, situation, values

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("asked", [DEDUCTION, VARIABLE])
def test_who_asks(monkeypatch, asked):
    case = {"private_pension_income": 13_636, "part_2_capital_income": 600, "part_2_capital_income_in_private_pension": 600, "part_2_capital_value": 10_000}
    simulation = Simulation(situation=situation([case]))
    values(simulation, TAX)
    formulas = simulation.tax_benefit_system.variables[TAX].formulas
    [(start, original)] = formulas.items()
    out = []

    def evaluated(person, period, parameters):
        tax = original(person, period, parameters)
        names = []
        for f in traceback.extract_stack():
            if "policyengine_uk/" in f.filename and "/tests/" not in f.filename and "simulation.py" not in f.filename:
                names.append(f"{f.filename.split('/')[-1][:-3]}:{f.name}:{f.lineno}")
        out.append(f"{len(out)} {person.simulation.branch_name} tax={float(np.sum(tax)):.2f} <- {' > '.join(names[-7:])}")
        return tax

    monkeypatch.setitem(formulas, start, evaluated)
    result = float(values(simulation, asked)[0])
    pytest.fail(f"WHO {asked} = {result:.2f}, {len([o for o in out if BRANCH in o])} evaluations" + "".join(f"\nWHO {o}" for o in out))

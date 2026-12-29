"""Diagnostic, red on purpose: names the callers of each evaluation of the tax in a comparison."""
import traceback
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_council_tax_reduction_tax_relief_branches import BRANCH, DEDUCTION, TAX, VARIABLE, situation, values

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def test_who_asks(monkeypatch):
    case = {"private_pension_income": 13_636, "part_2_capital_income": 600, "part_2_capital_income_in_private_pension": 600, "part_2_capital_value": 10_000}
    simulation = Simulation(situation=situation([case]))
    values(simulation, TAX)
    formulas = simulation.tax_benefit_system.variables[TAX].formulas
    [(start, original)] = formulas.items()
    out = []

    def evaluated(person, period, parameters):
        tax = original(person, period, parameters)
        names = [f.name for f in traceback.extract_stack() if "policyengine_uk" in f.filename and "/tests/" not in f.filename and f.name not in ("calculate", "formula_wrapper")]
        out.append(f"{person.simulation.branch_name} tax={float(np.sum(tax)):.2f} <- {' > '.join(names[-9:])}")
        return tax

    monkeypatch.setitem(formulas, start, evaluated)
    result = {v: float(values(simulation, v)[0]) for v in (DEDUCTION, VARIABLE, "council_tax_reduction", "private_pension_income")}
    pytest.fail("WHO " + str(result) + "\nWHO " + "\nWHO ".join(out))

"""Throwaway: a return entered for one person, and what others in the simulation then owe."""
import pytest
from policyengine_uk import Simulation
FLAG = "student_loan_repaid_through_tax_return"


@pytest.mark.parametrize("together", [True, False])
def test_couple(together):
    y, out = 2025, []
    for flag in (None, True):
        a = {"age": {y: 38}, "student_loan_plan": {y: "PLAN_2"}, "employment_income": {y: 20000}, "property_income": {y: 60000}}
        b = {"age": {y: 38}, "student_loan_plan": {y: "PLAN_2"}, "self_employment_income": {y: 43470}}
        if flag:
            a[FLAG] = {y: True}
        groups = {"x": {"members": ["a", "b"]}} if together else {"x": {"members": ["a"]}, "z": {"members": ["b"]}}
        s = Simulation(situation={"people": {"a": a, "b": b}, "benunits": groups, "households": groups})
        out.append(f"@C together={together} flag={flag}: {s.calculate('student_loan_repayment', y).tolist()} files {s.calculate('student_loan_repaid_through_tax_return', y).tolist()} rate {s.calculate('plan_2_interest_rate', y).tolist()}")
    pytest.fail("\n" + "\n".join(out), pytrace=False)

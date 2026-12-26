"""Throwaway look at one family; not for the pull request."""
import pytest
from policyengine_uk import Simulation

def test_print():
    y = 2020
    people = {"a": {"age": {y: 45}, "employment_income": {y: 110_000}, "coronavirus_critical_worker_extra_income": {y: 20_000}},
              "c": {"age": {y: 11}, "date_of_birth": {y: 20090505}, "childcare_expenses": {y: 6_000}}}
    s = Simulation(situation={"people": people, "benunits": {"b": {"members": ["a", "c"]}}, "households": {"h": {"members": ["a", "c"]}}})
    v = {k: s.calculate(k, y).tolist() for k in ("tax_free_childcare", "tax_free_childcare_child_share_of_year", "tax_free_childcare_eligible_declaration_periods")}
    pytest.fail(f"CRITICAL {v}", pytrace=False)

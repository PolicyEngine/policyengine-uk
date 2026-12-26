"""Throwaway: how many people the supplement's own pricing works out."""
import numpy as np

import policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax as m
from policyengine_uk.tests.test_carers_allowance_supplement import COUNCIL_TENANT, NO_UC, simulate


def test_mem(monkeypatch):
    seen = []
    old = m.person_variable_with_inputs

    def counted(simulation, *args, **kwargs):
        seen.append(simulation.populations["person"].count)
        return old(simulation, *args, **kwargs)

    monkeypatch.setattr(m, "person_variable_with_inputs", counted)
    homes = [([{"age": 70, "state_pension": 0, "employment_income": 6_000, "private_pension_income": 15_000}], NO_UC, COUNCIL_TENANT)]
    homes += [([{"age": 70, "state_pension": 0, "care_hours": 0, "employment_income": 6_000, "private_pension_income": 15_000}], NO_UC, COUNCIL_TENANT)] * 50
    s = simulate(2025, homes)
    for v in ("housing_benefit", "pension_credit", "council_tax_benefit", "income_support"):
        s.calculate(v, 2025)
    print(seen)
    assert False, str(seen)

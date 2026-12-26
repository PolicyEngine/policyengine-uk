"""Throwaway. Not for merging."""
import pytest
from policyengine_uk import Simulation


def test_income():
    L = []
    for y in (2026, 2027, 2028, 2029, 2030):
        s = Simulation(situation=dict(people={"a": {"age": {y: 40}, "employment_income": {y: 60000}}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"], "region": {y: "LONDON"}}}))
        t = s.tax_benefit_system.parameters(str(y)).gov.dfe.adult_dependants_grant.taper
        L.append(f"{y} net {s.calculate('net_income', y)[0]:.2f} pay {s.calculate('employment_income', y)[0]:.2f} taxable {s.calculate('taxable_employment_income', y)[0]:.2f} {t.disregard} {t.threshold} {t.step} {t.rate}")
    pytest.fail("\n" + "\n".join(L))

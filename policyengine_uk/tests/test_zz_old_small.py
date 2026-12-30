import pytest
from policyengine_uk import Simulation


def test_old_years():
    for year in (2010, 2012, 2013, 2014, 2015):
        sim = Simulation(situation={
            "people": {"p": {"age": {year: 40}, "employment_income": {year: 30000}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "rent": {year: 6000}}},
        })
        for name in ("income_tax", "national_insurance", "capital_gains_tax",
                     "housing_benefit", "child_tax_credit", "household_net_income"):
            try:
                got = round(float(sim.calculate(name, year)[0]), 2)
            except Exception as e:
                got = f"{type(e).__name__}: {str(e)[:140]}"
            print("ROW", year, name, got)
    pytest.fail("printed on purpose")

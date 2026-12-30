import json
import pytest
from policyengine_uk import Simulation

NAMES = (
    "income_tax",
    "national_insurance",
    "capital_gains_tax",
    "housing_benefit",
    "pension_credit",
    "child_benefit",
    "working_tax_credit",
    "child_tax_credit",
    "income_support",
    "council_tax_reduction",
    "universal_credit",
    "household_net_income",
)
HOMES = {
    "worker": {"age": 40, "employment_income": 30000},
    "pensioner": {"age": 72, "private_pension_income": 9000},
    "trader": {"age": 50, "self_employment_income": 25000, "capital_gains": 20000},
}


def test_old_years():
    out = {}
    for home, person in HOMES.items():
        for year in range(2008, 2017):
            for name in NAMES:
                sim = Simulation(
                    situation={
                        "people": {"p": {k: {year: v} for k, v in person.items()}},
                        "benunits": {"b": {"members": ["p"]}},
                        "households": {
                            "h": {
                                "members": ["p"],
                                "rent": {year: 6000},
                                "council_tax": {year: 1200},
                            }
                        },
                    }
                )
                try:
                    got = round(float(sim.calculate(name, year)[0]), 2)
                except Exception as e:
                    got = f"{type(e).__name__}: {str(e)[:110]}"
                out[f"{home} {year} {name}"] = got
    for home in HOMES:
        for year in range(2008, 2017):
            print("ROW", home, year, json.dumps([out[f"{home} {year} {n}"] for n in NAMES]))
    pytest.fail("printed on purpose")

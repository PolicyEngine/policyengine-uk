import pytest
from policyengine_uk import Simulation

NAMES = ("universal_credit", "child_tax_credit", "working_tax_credit",
         "housing_benefit", "income_support", "household_net_income")


def test_values():
    for region in ("NORTHERN_IRELAND", "LONDON"):
        for year in (2015, 2016, 2017, 2018, 2019):
            for label, extra in (
                ("nothing", {}),
                ("declined", {"would_claim_uc": {year: False}}),
                ("reports", {"R": 1}),
                ("reports+hb", {"R": 1, "H": 1}),
            ):
                rep = extra.pop("R", 0)
                hb = extra.pop("H", 0)
                parent = {"age": {year: 35}, "employment_income": {year: 12000},
                          "weekly_hours": {year: 30}}
                if rep:
                    parent["child_tax_credit_reported"] = {year: 1}
                    parent["working_tax_credit_reported"] = {year: 1}
                if hb:
                    parent["housing_benefit_reported"] = {year: 1}
                sim = Simulation(situation={
                    "people": {"p": parent, "a": {"age": {year: 3}}, "b": {"age": {year: 4}}},
                    "benunits": {"u": {"members": ["p", "a", "b"], **extra}},
                    "households": {"h": {"members": ["p", "a", "b"], "region": {year: region},
                                         "rent": {year: 6000}, "council_tax": {year: 0}}},
                })
                out = []
                for n in NAMES:
                    try:
                        out.append(round(float(sim.calculate(n, year)[0]), 2))
                    except Exception as e:
                        out.append(type(e).__name__ + ": " + str(e)[:60])
                print("ROW", region[:3], year, label, out)
    pytest.fail("printed on purpose")

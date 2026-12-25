"""Throwaway look for the check of 2823."""

import re
from pathlib import Path

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)
from policyengine_uk.tests.test_employer_ni_comparison_inputs import (
    ALL_ARE,
    CHANGE,
    EDITS,
    OTHER_REFORM,
    RATE_AND_CAR_REFORM,
    after,
    before,
    household,
    results,
    several,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
RATES = ["marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost"]


@pytest.mark.parametrize("reform", [RATE_AND_CAR_REFORM, OTHER_REFORM, None])
@pytest.mark.parametrize("edit", EDITS)
def test_marginal_rates(edit, reform):
    edit = EDITS[edit]
    whole = Simulation(situation=household(**after(edit)), reform=reform)
    s = Simulation(situation=household(**before(edit)), reform=reform)
    for name, value in after(edit).items():
        s.set_input(name, 2030, np.array([value]))
    for name in RATES:
        assert s.calculate(name, 2030).item() == whole.calculate(name, 2030).item()


def test_the_page():
    text = Path("docs/book/assumptions/employer-ni-incidence.md").read_text()
    space = {}
    exec(re.findall(r"```python\n(.*?)```", text, re.S)[0], space)
    pytest.fail(
        "LOOK page "
        + str([[round(v, 2) for v in r["delta"].values()] for r in space["rows"].values()])
    )


def one(year, price=50_000, **more):
    return {
        "people": {
            "p": {
                "age": {year: 40},
                "employment_income": {year: 60_000},
                "company_car_list_price": {year: price},
                "company_car_co2_emissions": {year: 0},
                "company_car_fuel_type": {year: "ELECTRIC"},
                **{k: {year: v} for k, v in more.items()},
            }
        },
        "benunits": {"b": {"members": ["p"]}},
        "households": {"h": {"members": ["p"]}},
    }


def test_looks():
    out = []
    for year in range(2025, 2031):
        s = Simulation(situation=one(year))
        out.append([year] + [round(s.calculate(n, year).item(), 2) for n in ("employer_cost", "employment_income", CHANGE)])
    # The report's assigned baseline (3252): £59,969.22 on the pushed commit.
    for edit in (False, True):
        s = Simulation(situation=one(2030, 0 if edit else 50_000), reform=RATE_AND_CAR_REFORM)
        b = Simulation(situation=one(2030, 0 if edit else 50_000), reform=COMPANY_CAR_TAX_RISE_2030)
        s.baseline = b
        if edit:
            s.set_input("company_car_list_price", 2030, [50_000])
        out.append(["assigned", edit] + [round(s.calculate(n, 2030).item(), 2) for n in ("baseline_employer_cost", "employer_cost", "employment_income", CHANGE)])
    s = Simulation(situation=one(2030), reform=None)
    s.baseline = Simulation(situation=one(2030), reform=COMPANY_CAR_TAX_RISE_2030)
    out.append(["assigned, no reform"] + [round(s.calculate(n, 2030).item(), 2) for n in ("baseline_employer_cost", "employer_cost", "employment_income", CHANGE)])
    # Rebuilt with the same number of people, others.
    for r in (RATE_AND_CAR_REFORM, ALL_ARE, None):
        s = Simulation(situation=several(2), reform=r)
        s.calculate(CHANGE, 2030)
        s.build_from_situation(several(2, age=50, company_car_list_price=20_000))
        w = Simulation(situation=several(2, age=50, company_car_list_price=20_000), reform=r)
        out.append(["rebuilt", list(s.calculate(CHANGE, 2030)), list(w.calculate(CHANGE, 2030))])
    # Two years in one simulation, the later one edited.
    sit = household(2029, company_car_list_price=0)
    s = Simulation(situation=sit, reform=RATE_AND_CAR_REFORM)
    s.calculate(CHANGE, 2029), s.calculate(CHANGE, 2030)
    s.set_input("company_car_list_price", 2030, [40_000])
    out.append(["2030 only", s.calculate(CHANGE, 2029).item(), s.calculate(CHANGE, 2030).item(), s.calculate("ni_class_1a", 2029).item(), s.calculate("ni_class_1a", 2030).item()])
    s = Simulation(situation=sit)
    s.set_input("company_car_list_price", 2030, [40_000])
    out.append(["2030 only, no reform", s.calculate(CHANGE, 2030).item(), s.calculate(CHANGE, 2031).item(), s.calculate("employer_ni_response_consumer_incidence", 2030).item()])
    pytest.fail("LOOK\n" + "\n".join(map(str, out)))

"""Throwaway reading aid with made-up households. Not for merging."""

import re
from pathlib import Path

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario

TL = "gov.dwp.state_pension.triple_lock"
YOY = "gov.economic_assumptions.yoy_growth.triple_lock"
SPAN = "2030-01-01.2100-12-31"
FULL = {
    f"{TL}.include_earnings": {SPAN: True},
    f"{TL}.earnings_path_guarantee": {SPAN: False},
}
VARS = ["state_pension", "universal_credit", "pension_credit", "housing_benefit", "council_tax_benefit", "winter_fuel_allowance", "income_tax", "national_insurance", "household_net_income"]


def home(people, change=None, region="LONDON", tenure="RENT_PRIVATELY", rent=7800):
    y = 2032
    return Simulation(
        situation={
            "people": {f"p{i}": {k: {y: v} for k, v in p.items()} for i, p in enumerate(people)},
            "benunits": {"b": {"members": [f"p{i}" for i in range(len(people))], "claims_all_entitled_benefits": {y: True}}},
            "households": {"h": {"members": [f"p{i}" for i in range(len(people))], "region": {y: region}, "tenure_type": {y: tenure}, "rent": {y: rent}, "council_tax": {y: 1800}}},
        },
        reform=change,
    )


def test_show():
    out = []
    homes = {
        "couple 66 and 66": [dict(age=66, state_pension_reported=0), dict(age=66, state_pension_reported=14000)],
        "couple 80 and 66": [dict(age=80, state_pension_reported=14000), dict(age=66)],
        "couple 80 and 80": [dict(age=80, state_pension_reported=14000), dict(age=80)],
        "75, trade 3000, private 5000": [dict(age=75, state_pension_reported=6800, private_pension_income=5000, self_employment_income=3000)],
        "75, trade 0, private 8000": [dict(age=75, state_pension_reported=6800, private_pension_income=8000)],
    }
    for name, people in homes.items():
        a, b = home(people), home(people, FULL)
        out.append(name + ": " + " ".join(f"{v}:{float(b.calculate(v, 2032).sum()):.2f}{float(a.calculate(v, 2032).sum()) - float(b.calculate(v, 2032).sum()):+.2f}" for v in VARS))

    def rates(change=None, scenario=None):
        s = Simulation(situation={"people": {"p": {"age": {2026: 70}}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}}, reform=change, scenario=scenario)
        p = s.tax_benefit_system.parameters
        return " ".join(f"{p.get_child(YOY)(f'{y}-01-01') * 100:.4g}" for y in range(2029, 2036)) + f" | {p.gov.dwp.state_pension.new_state_pension.amount('2035-06-01'):.2f}"

    out.append("baseline " + rates())
    out.append("off 2031 only " + rates({f"{TL}.active": {"2031-01-01.2031-12-31": False}}))
    out.append("yoy 2031 5% " + rates({YOY: {"2031-01-01.2031-12-31": 0.05}}))
    out.append("outturn 2031 5% " + rates({f"{TL}.outturn": {"2031-01-01.2031-12-31": 0.05}}))
    out.append("guarantee from 2028 " + rates({f"{TL}.earnings_path_guarantee": {"2028-01-01.2100-12-31": True}}))
    page = (Path(__file__).parents[2] / "docs/book/programs/gov/dwp/state-pension.md").read_text()
    code = [c for c in re.findall(r"```python\n(.*?)```", page, re.S) if "earnings_path_guarantee" in c]
    out.append(f"page examples {len(code)}")
    for c in code:
        out.append("page example " + rates(scenario=eval(c)))
    pytest.fail("\n".join(out), pytrace=False)

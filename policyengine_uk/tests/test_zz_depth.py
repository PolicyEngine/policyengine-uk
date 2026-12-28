import sys
import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2024
REFORM = {
    "gov.simulation.labour_supply_responses.income_elasticity": {"2024-01-01.2100-12-31": -0.05},
    "gov.simulation.labour_supply_responses.substitution_elasticity": {"2024-01-01.2100-12-31": 0.25},
    "gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01.2100-12-31": 0.21},
}


def home(second, roles, plain):
    a = {"age": {Y: 70}}
    if not plain:
        a.update({"state_pension_type": {Y: "BASIC"}, "state_pension_reported": {Y: 5_200}, "state_pension_split_type": {Y: "BASIC"}, "state_pension_flat_share": {Y: 0}, "state_pension_addon_weekly_base": {Y: 100}, "property_rental_income": {Y: 800}, "property_income": {Y: 800}, "property_finance_costs": {Y: 200}})
    b = {"age": {Y: second}, "employment_income": {Y: 30_000}}
    if roles:
        a["is_claimant_or_partner"] = {Y: True}
        b["is_claimant_or_partner"] = {Y: True}
    return {"people": {"a": a, "b": b}, "benunits": {"bu": {"members": ["a", "b"], "is_married": {Y: True}}}, "households": {"hh": {"members": ["a", "b"]}}}


def test_depth():
    out = [f"DEPTH limit {sys.getrecursionlimit()}"]
    for second, roles, plain in ((50, False, False), (55, False, False), (50, True, False), (50, False, True), (55, False, True), (68, False, False)):
        worst = [0]

        def prof(frame, event, arg):
            if event == "call":
                n, f = 0, frame
                while f is not None:
                    n, f = n + 1, f.f_back
                worst[0] = max(worst[0], n)

        for limit in (1_000, 1_050, 1_100, 1_200, 1_400, 2_000):
            sys.setrecursionlimit(limit)
            try:
                Simulation(situation=home(second, roles, plain), reform=REFORM).calculate("household_net_income", Y)
                out.append(f"{second} roles {roles} plain {plain}: fits in {limit}")
                break
            except Exception as e:
                last = str(e)[:80]
        else:
            out.append(f"{second} roles {roles} plain {plain}: fails at 2000 {last}")
        sys.setrecursionlimit(1_000)
    pytest.fail("\n".join(out), pytrace=False)

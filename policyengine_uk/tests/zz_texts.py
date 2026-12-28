import sys
import numpy as np
from policyengine_uk import Simulation

Y = 2026


def home(people, region, married, **house):
    ids = list(people)
    return Simulation(situation=dict(
        people={k: {x: {Y: y} for x, y in v.items()} for k, v in people.items()},
        benunits={"b": {"members": ids, "is_married": {Y: married}, "would_claim_housing_benefit": {Y: True}, "would_claim_uc": {Y: True}, "would_claim_pc": {Y: True}}},
        households={"h": {"members": ids, "region": {Y: region}, **{k: {Y: v} for k, v in house.items()}}}))


def show(label, s):
    print(label + "|" + "|".join(f"{v}={np.round(np.asarray(s.calculate(v, Y, map_to='household'), dtype=float), 2)}" for v in ("household_net_income", "council_tax_benefit", "housing_benefit", "pension_credit", "universal_credit", "income_tax")))


rent = dict(rent=0, council_tax=1400, tenure_type="RENT_FROM_COUNCIL")
for name in ("private_pension_income",):
    show("Wales couple", home({"a": {"age": 60, name: 13000, "self_employment_income": 2000, "gift_aid": 1500}, "c": {"age": 58}}, "WALES", True, **{**rent, "rent": 6000}))
    old = {"age": 74, "state_pension_reported": 12000, name: 2000, "employment_income": 500, "gift_aid": 2000}
    show("London 74", home({"a": old}, "LONDON", False, **{**rent, "rent": 8000}))
    show("London 74, deduction entered", home({"a": {**old, "legacy_means_test_deducted_income_tax": 500 if len(sys.argv) < 2 else float(sys.argv[1])}}, "LONDON", False, **{**rent, "rent": 8000}))
    show("UC couple", home({"a": {"age": 45, name: 12570, "gift_aid": 1000}, "c": {"age": 43, "employment_income": 20000}, "d": {"age": 5}}, "LONDON", True, **{**rent, "rent": 9000, "tenure_type": "RENT_PRIVATELY"}))

import sys, json
from pathlib import Path
import numpy as np
import policyengine_uk
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

print("tree", Path(policyengine_uk.__file__).parents[1])
sys.setrecursionlimit(5000)
W, G = "employment_income", "gift_aid"
Y = 2026


def sim(homes, reform=None, married=True, year=Y, region="LONDON", trace=False):
    people, bens, hh = {}, {}, {}
    for h, m in enumerate(homes):
        names = [f"p{h}_{i}" for i in range(len(m))]
        for n, f in zip(names, m):
            people[n] = {"age": {year: 45}, **{k: {year: v} for k, v in f.items()}}
        bens[f"b{h}"] = {"members": names, "is_married": {year: married and len(m) == 2}}
        hh[f"h{h}"] = {"members": names, "region": {year: region}}
    return Simulation(situation=dict(people=people, benunits=bens, households=hh), reform=reform, trace=trace)


def show(label, s, year=Y):
    out = [label]
    for v in ("makes_marriage_allowance_election", "uses_property_allowance", "gift_aid_charge", "income_tax", "household_net_income"):
        a = np.asarray(s.calculate(v, year))
        out.append(f"{v}={[round(float(x), 4) for x in a]}")
    print(" ; ".join(out))


class Neutral(Reform):
    def apply(self):
        self.neutralize_variable("gift_aid_charge")


class NeutralGross(Reform):
    def apply(self):
        self.neutralize_variable("gift_aid_grossed_up")


class Abolish(Reform):
    def apply(self):
        self.parameters.gov.add_child("abolitions", ParameterNode("gov.abolitions", data={"gift_aid_charge": {"values": {"2010-01-01": True}}}))


LAND = dict(property_income=3000, property_rental_income=3000, property_finance_costs=2000)
couple = [[{W: 13830, G: g}, {W: 12569}] for g in (0, 1.2, 1008)]
# The Marriage Allowance or the route costs a donor cover for the gift.
lets = [[{W: w, G: g, "property_income": r, "property_rental_income": r, "property_finance_costs": c}] for w in (9000, 12000, 12569, 13000) for g in (400, 1000, 3000) for r, c in ((3000, 2000), (2500, 2300), (1500, 1400))]


def case(label, f):
    try:
        f(label)
    except BaseException as e:
        print(label, "RAISES", type(e).__name__, str(e)[:200].replace("\n", " "))



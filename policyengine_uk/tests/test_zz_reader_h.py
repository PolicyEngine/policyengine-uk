"""Reader's throwaway comparison. Not for merging."""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import *


def make(kind):
    class is_higher_earner(Variable):
        value_type = bool
        entity = Person
        label = "x"
        definition_period = YEAR

        def formula(person, period, parameters):
            income = person("adjusted_net_income", period)
            age = person("age", period)
            if kind == "old":
                return person.get_rank(person.benunit, -income - age * 1e-6) == 0
            unit = person.benunit.members_entity_id
            head = person("is_benunit_head", period)
            order = np.lexsort((~head, -age, -income, unit))
            first = np.unique(unit[order], return_index=True)[1]
            out = np.zeros(person.count, dtype=bool)
            out[order[first]] = True
            return out

    class swap(Reform):
        def apply(self):
            self.update_variable(is_higher_earner)

    return swap


REGIONS = ["NORTH_EAST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
LEVELS = [-5000, 0, 100, 12570, 50000, 50001, 55000, 59999, 60000, 60200, 70000, 79999, 80000, 100000, 125140, 250000]
YEARS = [2015, 2018, 2021, 2023, 2024, 2026, 2028]


def draw(year, n=260):
    r = np.random.default_rng(year)
    homes = []
    for h in range(n):
        region = str(r.choice(REGIONS))
        fams = []
        for f in range(1 + (r.random() < 0.25)):
            kids = int(r.integers(0, 4))
            level = float(r.choice(LEVELS)) + float(r.choice([0, 0, 0.1, 0.37]))
            tie = r.random() < 0.7
            other = level if tie else float(r.choice(LEVELS))
            a1 = int(r.integers(25, 70))
            a2 = a1 if r.random() < 0.2 else int(r.integers(25, 70))
            members = []
            single = r.random() < 0.15
            claimant = int(r.integers(0, 2)) if not single else 0
            split = r.random() < 0.4
            for k, (inc, age) in enumerate([(level, a1), (other, a2)][: 1 if single else 2]):
                p = {"age": age, "is_claimant_or_partner": True, "is_parent": kids > 0}
                if inc < 0:
                    p["self_employment_income"] = inc
                elif k == 1 and split and inc > 0:
                    part = float(r.choice([0, 0.3, 0.5])) * inc
                    p["employment_income_before_lsr"] = part
                    p[str(r.choice(["dividend_income", "savings_interest_income", "private_pension_income"]))] = inc - part
                else:
                    p["employment_income_before_lsr"] = inc
                if k == claimant and kids:
                    p["child_benefit_reported"] = 1000.0
                members.append(p)
            for _ in range(kids):
                members.append({"age": int(r.integers(0, 16)), "is_claimant_or_partner": False})
            unit = {"would_claim_child_benefit": True}
            fams.append((members, unit, r.random() < 0.3))
        homes.append((region, fams, float(r.choice([0, 9000, 30000]))))
    return homes


def situation(homes, year, reverse=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (region, fams, rent) in enumerate(homes):
        everyone = []
        for f, (members, unit, hb) in enumerate(fams):
            names = [f"p{h}_{f}_{k}" for k in range(len(members))]
            order = names[::-1] if reverse else names
            for name in order:
                p = dict(members[int(name.split("_")[2])])
                if hb and year < 2024 and name.endswith("_0"):
                    p["housing_benefit_reported"] = 3000.0
                s["people"][name] = {k: {year: v} for k, v in p.items()}
            s["benunits"][f"b{h}_{f}"] = {"members": order, **{k: {year: v} for k, v in unit.items()}}
            everyone += order
        s["households"][f"h{h}"] = {
            "members": everyone,
            "region": {year: region},
            "rent": {year: rent},
            "tenure_type": {year: "RENT_PRIVATELY"},
        }
    return s


V = ["is_higher_earner", "CB_HITC", "income_tax", "adjusted_net_income"]
F = ["child_benefit", "housing_benefit", "universal_credit", "council_tax_reduction"]


def run(homes, year, reverse=False, reform=None):
    s = situation(homes, year, reverse)
    sim = Simulation(situation=s, reform=reform)
    out = {}
    for v in V:
        out[v] = dict(zip(s["people"], np.asarray(sim.calculate(v, year)).tolist()))
    for v in F:
        out[v] = dict(zip(s["benunits"], np.asarray(sim.calculate(v, year)).tolist()))
    out["net"] = dict(zip(s["households"], np.asarray(sim.calculate("household_net_income", year)).tolist()))
    return out



@pytest.mark.parametrize("year", [2018, 2026])
def test_residual(year):
    homes = draw(year)
    new, nrev = run(homes, year, reform=make("new")), run(homes, year, True, make("new"))
    same_age = other = 0
    lines = []
    for h, (region, fams, rent) in enumerate(homes):
        for f, (members, unit, hb) in enumerate(fams):
            n = [f"p{h}_{f}_{k}" for k in range(len(members))]
            inc = [new["adjusted_net_income"][x] for x in n]
            if [new["is_higher_earner"][x] for x in n] != [nrev["is_higher_earner"][x] for x in n]:
                same = len(n) > 1 and members[0]["age"] == members[1]["age"] and inc[0] == inc[1]
                same_age += same
                other += not same
                if not same:
                    lines.append(f"  other: {members} {inc}"[:380])
            if len(n) > 1 and members[1]["is_claimant_or_partner"] and 0 < abs(inc[0] - inc[1]) < 0.05:
                lines.append(f"  near tie {members[0]} {members[1]} {inc[:2]}"[:380])
    pytest.fail(f"R{year} moves on reversal: same age and income {same_age}, other {other}\n" + "\n".join(lines[:8]), pytrace=False)


def test_mother_claims_housing_benefit():
    """The mother, 38, claims Child Benefit and has pay; the father, 42, has dividends."""
    lines = []
    year = 2018
    for name in ("old", "new"):
        for order in (["mother", "father"], ["father", "mother"]):
            facts = {
                "mother": {"age": 38, "gender": "FEMALE", "is_parent": True, "is_claimant_or_partner": True, "employment_income": 70000, "child_benefit_reported": 1076, "housing_benefit_reported": 3000},
                "father": {"age": 42, "gender": "MALE", "is_parent": True, "is_claimant_or_partner": True, "dividend_income": 70000},
                "child": {"age": 4, "is_claimant_or_partner": False},
            }
            who = order + ["child"]
            s = {
                "people": {n: {k: {year: v} for k, v in facts[n].items()} for n in who},
                "benunits": {"b": {"members": who, "would_claim_uc": {year: False}}},
                "households": {"h": {"members": who, "region": {year: "LONDON"}, "rent": {year: 90000}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}},
            }
            sim = Simulation(situation=s, reform=make(name))
            g = lambda v: np.asarray(sim.calculate(v, year)).tolist()
            lines.append(f"HBN {name} {order}: charge {dict(zip(who, g('CB_HITC')))} net earnings {g('housing_benefit_net_earnings')} HB {g('housing_benefit')} net {g('household_net_income')}")
    pytest.fail("\n".join(lines), pytrace=False)


def test_household_based_reform():
    lines = []
    for names in (["old", "young"], ["young", "old"]):
        ages = {"old": 42, "young": 38}
        s = {
            "people": {**{n: {"age": {2026: ages[n]}, "is_parent": {2026: True}, "employment_income": {2026: 35000}} for n in names}, "child": {"age": {2026: 4}}},
            "benunits": {"b": {"members": names + ["child"]}},
            "households": {"h": {"members": names + ["child"]}},
        }
        sim = Simulation(situation=s, reform={"gov.contrib.conservatives.cb_hitc_household": {"2020-01-01.2100-12-31": True}})
        lines.append(f"HBR {names} {np.asarray(sim.calculate('CB_HITC', 2026)).tolist()} {np.asarray(sim.calculate('is_higher_earner', 2026)).tolist()}")
    pytest.fail("\n".join(lines), pytrace=False)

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


@pytest.mark.parametrize("year", YEARS)
def test_compare(year):
    homes = draw(year)
    installed = run(homes, year)
    old, new = run(homes, year, reform=make("old")), run(homes, year, reform=make("new"))
    rev, orev = run(homes, year, reverse=True), run(homes, year, True, make("old"))
    nrev = run(homes, year, True, make("new"))
    same_old = all(installed[v] == old[v] for v in installed)
    same_new = all(installed[v] == new[v] for v in installed)
    lines = [f"Y{year} installed==old {same_old} installed==new {same_new} people {len(old['CB_HITC'])}"]
    moved = tie_moved = other_moved = 0
    law = {"old": [0, 0], "new": [0, 0]}
    worse = better = 0
    near = 0
    ordered = {"old": 0, "new": 0}
    famnet = []
    ex = []
    for h, (region, fams, rent) in enumerate(homes):
        for f, (members, unit, hb) in enumerate(fams):
            n = [f"p{h}_{f}_{k}" for k in range(len(members))]
            adults = [x for x, m in zip(n, members) if m["is_claimant_or_partner"]]
            who = {k: [x for x in n if d["is_higher_earner"][x]] for k, d in (("old", old), ("new", new), ("orev", orev), ("nrev", nrev))}
            assert all(len(w) == 1 for w in who.values())
            ordered["old"] += who["old"] != who["orev"]
            ordered["new"] += who["new"] != who["nrev"]
            inc = [old["adjusted_net_income"][x] for x in adults]
            tie = len(adults) == 2 and inc[0] == inc[1]
            near += len(adults) == 2 and 0 < abs(inc[0] - inc[1]) < 0.05
            if who["old"] != who["new"]:
                moved += 1
                tie_moved += tie
                other_moved += not tie
            charge = {k: sum(d["CB_HITC"][x] for x in n) for k, d in (("old", old), ("new", new))}
            if tie and charge["new"] > 0:
                claimant = [x for x, m in zip(n, members) if m.get("child_benefit_reported")][0]
                ok = {k: who[k] == [claimant] for k in ("old", "new")}
                for k in ok:
                    law[k][0 if ok[k] else 1] += 1
                worse += ok["old"] and not ok["new"]
                better += ok["new"] and not ok["old"]
        d = new["net"][f"h{h}"] - old["net"][f"h{h}"]
        if abs(d) > 0.5:
            famnet.append(round(d, 2))
            parts = {v: round(sum(new[v][b] - old[v][b] for b in new[v] if b.startswith(f"b{h}_")), 1) for v in F}
            parts["tax"] = round(sum(new["income_tax"][p] - old["income_tax"][p] for p in new["income_tax"] if p.startswith(f"p{h}_")), 1)
            parts["hitc"] = round(sum(new["CB_HITC"][p] - old["CB_HITC"][p] for p in new["CB_HITC"] if p.startswith(f"p{h}_")), 1)
            ex.append(f"{region} d{d:.0f} {parts}")
    lines.append(f"  higher earner moved {moved}: exact tie {tie_moved}, not a tie {other_moved}; near ties <5p {near}; moves on reversal old {ordered['old']} new {ordered['new']}")
    lines.append(f"  tie and charge>0: right by 681B (claimant) / wrong: old {law['old']} new {law['new']}; new breaks {worse} mends {better}")
    lines.append(f"  net income changes {len(famnet)}: {famnet[:12]}")
    lines += ["  " + e for e in ex[:3]]
    lines.append(f"  totals installed hitc {sum(installed['CB_HITC'].values()):.0f} tax {sum(installed['income_tax'].values()):.0f} net {sum(installed['net'].values()):.0f}; reversed hitc {sum(rev['CB_HITC'].values()):.0f}")
    pytest.fail("\n".join(lines), pytrace=False)


def test_mother_who_claims():
    """681B(3): Child Benefit is paid to the mother, 38. The father is 42."""
    lines = []
    for year in (2018, 2026):
        for inc in (70000, 70001):
            s = {
                "people": {
                    "mother": {"age": {year: 38}, "gender": {year: "FEMALE"}, "is_parent": {year: True}, "employment_income": {year: 70000}, "child_benefit_reported": {year: 1406}},
                    "father": {"age": {year: 42}, "gender": {year: "MALE"}, "is_parent": {year: True}, "employment_income": {year: inc}},
                    "child": {"age": {year: 4}},
                },
                "benunits": {"b": {"members": ["mother", "father", "child"]}},
                "households": {"h": {"members": ["mother", "father", "child"]}},
            }
            sim = Simulation(situation=s)
            lines.append(f"MF {year} father {inc}: charge mother, father, child {np.asarray(sim.calculate('CB_HITC', year)).tolist()} tax {np.asarray(sim.calculate('income_tax', year)).tolist()}")
    pytest.fail("\n".join(lines), pytrace=False)


def test_household_based_reform():
    lines = []
    for flip in (0, 1):
        names = ["old", "young"][:: -1 if flip else 1]
        ages = {"old": 42, "young": 38}
        s = {
            "people": {**{n: {"age": {2026: ages[n]}, "is_parent": {2026: True}, "employment_income": {2026: 35000}} for n in names}, "child": {"age": {2026: 4}}},
            "benunits": {"b": {"members": names + ["child"]}},
            "households": {"h": {"members": names + ["child"]}},
        }
        sim = Simulation(situation=s, reform={"gov.contrib.conservatives.cb_hitc_household": {"2026": True}})
        lines.append(f"HB reform {names} {np.asarray(sim.calculate('CB_HITC', 2026)).tolist()}")
    pytest.fail("\n".join(lines), pytrace=False)

"""Throwaway table for a review. Not for merging."""
import random
from collections import Counter
from fractions import Fraction
from math import floor
from unittest.mock import patch

import numpy as np
import pytest

from policyengine_uk import Simulation
import importlib

mod = importlib.import_module("policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with")

# Reg 74(1), (2): lowest, bands (upper limit, amount), top.
LAW = {
    2015: (14.55, [(129, 14.55), (189, 33.40), (246, 45.85), (328, 75.05), (408, 85.45)], 93.80),
    2019: (15.60, [(143, 15.60), (209, 35.85), (272, 49.20), (363, 80.55), (451, 91.70)], 100.65),
    2024: (19.30, [(176, 19.30), (256, 44.40), (334, 60.95), (445, 99.65), (554, 113.50)], 124.55),
    2026: (20.40, [(192, 20.40), (279, 46.85), (365, 64.35), (485, 105.20), (605, 119.85)], 131.45),
}
REGIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
RES = ["EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"]
KINDS = ["full", "zero", "pence", "weekly", "lodger", "missing", "short", "over", "negative", "none", "equal", "personal", "pennyoff"]


def main_weights(benunit, period, tenants):
    claim, family, complete, weights = mod.direct_rent_weights(benunit, period)
    return claim, family, complete, weights, claim, family


def charge(year, weekly):
    low, bands, top = LAW[year]
    if weekly == 0:
        return low
    for limit, amount in bands:
        if weekly < limit:
            return amount
    return top


def pence(x):
    return int(round(x * 100))


def draw(year, count, seed):
    r = random.Random(seed)
    people, units, homes, info = {}, {}, {}, []
    y = str(year)
    for h in range(count):
        n = r.choice([1, 2, 2, 2, 3, 4])
        kind = KINDS[h % len(KINDS)]
        old = r.random() < 0.6 or year == 2026
        bill = r.choice([6000, 9000, 12000, 15600, 7333.33])
        cuts = sorted(r.randint(0, 100) for _ in range(n - 1))
        w = [b - a for a, b in zip([0] + cuts, cuts + [100])]
        amounts = [round(bill * x / 100, 2) for x in w]
        if kind == "zero":
            amounts = [0.0] * n
            amounts[r.randrange(n)] = bill
        elif kind == "weekly":
            wk = [r.randint(1000, 20000) / 100 for _ in range(n)]
            amounts = [round(x * 52, 2) for x in wk]
        elif kind == "equal":
            amounts = [round(bill / n, 2)] * n
        if kind in ("full", "pence", "lodger", "personal", "zero", "missing", "negative", "none", "weekly", "equal"):
            bill = round(sum(amounts), 2)
        lodging = [0] * n
        if kind == "lodger" and n > 1:
            lodging[r.randrange(1, n)] = 1500
        given = [round(a + l, 2) for a, l in zip(amounts, lodging)]
        if kind == "missing":
            given[r.randrange(n)] = None
        if kind == "short":
            given = [round(a * 0.8, 2) for a in given]
        if kind == "over":
            given = [round(a * 1.5, 2) for a in given]
        if kind == "pennyoff":
            given[0] = round(given[0] + 0.01, 2)
        if kind == "negative" and n > 1:
            given[0] -= 5000; given[1] += 5000
        if kind in ("none", "personal"):
            given = [None] * n
        members, fams = [], []
        region = r.choice(REGIONS)
        for t in range(n):
            a = f"h{h}t{t}a"
            couple = r.random() < 0.35
            age = r.randint(67, 85) if old else r.randint(35, 60)
            people[a] = {"age": {y: age}, "is_household_head": {y: t == 0}, "is_benunit_head": {y: True},
                         "is_liable_for_household_rent": {y: True}, "employment_income": {y: r.choice([0, 0, 0, 5200])}}
            mem = [a]
            if kind == "personal":
                people[a]["personal_rent"] = {y: amounts[t]}
            if lodging[t]:
                people[a]["rent_paid_as_lodger"] = {y: lodging[t]}
            both = False
            if couple:
                b = f"h{h}t{t}b"
                both = r.random() < 0.5
                people[b] = {"age": {y: age - 1}, "is_household_head": {y: False}, "is_benunit_head": {y: False}, "is_married": {y: True},
                             "is_liable_for_household_rent": {y: both}}
                people[a]["is_married"] = {y: True}
                mem.append(b)
            u = {"members": mem, "would_claim_uc": {y: False}, "is_married": {y: couple}}
            if given[t] is not None:
                u["benunit_rent"] = {y: given[t]}
            units[f"h{h}t{t}"] = u
            members += mem
            fams.append(couple)
        for p in members:
            people[p].pop("is_married", None)
        nds = []
        for d in range(r.choice([0, 1, 1, 2, 3])):
            res = r.choice([RES[0], RES[0]] + RES)
            weekly = r.choice([0, 0, 150, 230, 300, 400, 550, 900])
            name = f"h{h}n{d}"
            people[name] = {"age": {y: r.randint(28, 55)}, "is_household_head": {y: False}, "is_liable_for_household_rent": {y: False},
                            "employment_income": {y: weekly * 52}, "weekly_hours": {y: 37 if weekly else 0}}
            units[name] = {"members": [name], "non_dependant_normally_resides_with": {y: res}, "would_claim_uc": {y: False}, "would_claim_pc": {y: False}}
            members.append(name)
            nds.append((res, weekly))
        homes[f"h{h}"] = {"members": members, "rent": {y: bill}, "region": {y: region},
                          "tenure_type": {y: r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY"])}}
        info.append(dict(h=h, n=n, kind=kind, bill=bill, amounts=amounts, given=given, nds=nds, region=region, fams=fams, old=old))
    return dict(people=people, benunits=units, households=homes), info


def law(year, home):
    """Each tenant family's deductions, or None where the law's shares need a split nobody gave."""
    n, a = home["n"], [pence(x) for x in home["amounts"]]
    out = [0] * n
    for res, weekly in home["nds"]:
        c = pence(charge(year, weekly))
        hosts = list(range(n))
        if n > 1 and res == RES[1]:
            hosts = [0]
        if n > 1 and res == RES[2]:
            hosts = list(range(1, n))
        total = sum(a[i] for i in hosts)
        if len(hosts) == 1:
            out[hosts[0]] += c
            continue
        if total == 0:
            return None
        for i in hosts:
            out[i] += floor(Fraction(c * a[i], total) + Fraction(1, 2))
    return [x * 52 / 100 for x in out]


READ = ["housing_benefit_non_dep_deductions", "housing_benefit", "housing_benefit_eligible_rent", "uc_eligible_rent", "council_tax_benefit", "universal_credit", "LHA_eligible"]


def run(year, reform, count=130, seed=0):
    situation, info = draw(year, count, seed)
    def values():
        sim = Simulation(situation=situation, reform=reform)
        return {v: np.array(sim.calculate(v, year), dtype=float) for v in READ if v in sim.tax_benefit_system.variables}
    new = values()
    with patch.object(mod, "_hb_rent_weights", main_weights):
        old = values()
    names = list(situation["benunits"])
    at = {n: i for i, n in enumerate(names)}
    lines, kinds, moved = [], Counter(), Counter()
    agree = differ = mainok = 0
    gain = loss = (0, None)
    for v in READ[2:]:
        if v in new and not np.array_equal(new[v], old[v]):
            lines.append(f"{v} CHANGED in {(new[v] != old[v]).sum()}")
    for home in info:
        rows = [at[f"h{home['h']}t{t}"] for t in range(home["n"])]
        d = new[READ[0]][rows]; o = old[READ[0]][rows]
        b = (new["housing_benefit"] - old["housing_benefit"])[rows]
        kinds[home["kind"], home["n"] > 1] += 1
        if (d != o).any():
            moved[home["kind"], home["region"][:2], home["old"]] += 1
        for t, x in enumerate(b):
            if x > gain[0]: gain = (x, (home, t))
            if x < loss[0]: loss = (x, (home, t))
        if home["kind"] in ("full", "zero", "pence", "weekly", "lodger", "equal", "personal"):
            e = law(year, home)
            if e is None:
                moved["law gives no share"] += 1
                if (d != o).any(): lines.append(f"NOLAW moved {home} new {d} old {o}")
                continue
            if np.allclose(d, e, atol=0.006):
                agree += 1
            else:
                differ += 1
                if len(lines) < 12:
                    lines.append(f"DIFF {home['kind']} n{home['n']} bill{home['bill']} a{home['amounts']} g{home['given']} nd{home['nds']} c{home['fams']} old{home['old']} law{np.round(e,2)} new{np.round(d,2)} main{np.round(o,2)}")
            if np.allclose(o, e, atol=0.006): mainok += 1
        elif (d != o).any():
            lines.append(f"MOVED {home['kind']} {home['given']} bill {home['bill']} new{d} old{o}")
    lines.append(f"agree {agree} differ {differ} main agreed {mainok}; homes moved by kind {sum(moved.values())}")
    lines.append(str(sorted(Counter(k[0] for k in moved.elements() if isinstance(k, tuple)).items())))
    lines.append(str(sorted(Counter(str(k[1:]) for k in moved.elements() if isinstance(k, tuple)).items())))
    for tag, (x, w) in (("gain", gain), ("loss", loss)):
        lines.append(f"{tag} {x:.2f} {w and (w[0]['given'], w[0]['nds'], w[1])}")
    return [f"## {year} {'reform' if reform else 'law'}"] + lines


@pytest.mark.parametrize("year,reform", [(2015, 0), (2019, 0), (2024, 0), (2026, 0), (2026, 1)])
def test_table(year, reform):
    r = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01.2027-12-31": 15000},
         "gov.dwp.housing_benefit.means_test.withdrawal_rate": {"2026-01-01.2027-12-31": 0.5}} if reform else None
    pytest.fail("\n".join(x[:380] for x in run(year, r, seed=year * 7 + reform)))

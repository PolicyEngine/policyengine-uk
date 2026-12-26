import hashlib
import random
import traceback
from collections import Counter

import numpy as np
import pytest

from policyengine_uk import Simulation

NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_WEST"]
PP = "gov.treasury.cost_of_living_support.pensioners"
WF = "gov.dwp.winter_fuel_payment"


def build(homes, year, reform=None):
    people, bus, hhs = {}, {}, {}
    for h, home in enumerate(homes):
        members = []
        for u, unit in enumerate(home["units"]):
            names = [f"h{h}_{u}_{i}" for i in range(len(unit))]
            for n, p in zip(names, unit):
                people[n] = {k: {year: v} for k, v in p.items()}
            bus[f"b{h}_{u}"] = {"members": names}
            members += names
        hhs[f"h{h}"] = {
            "members": members,
            "region": {year: home.get("region", "LONDON")},
            **{k: {year: v} for k, v in home.get("facts", {}).items()},
        }
    return Simulation(
        situation={"people": people, "benunits": bus, "households": hhs}, reform=reform
    )


def strand(sim, year):
    c = lambda v: np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
    return (
        c("cost_of_living_support_payment")
        - c("cost_of_living_means_tested_payment")
        - c("cost_of_living_disability_payment")
    )


def each(sim, year):
    try:
        return np.asarray(sim.calculate("cost_of_living_pensioner_payment", year), float)
    except Exception as e:
        return None



LAST = {2022: 20220925, 2023: 20230924}  # last day of each qualifying week


def born(b, year):
    return {"age": year - b // 10_000 - (b % 10_000 > 1006), "date_of_birth": b}


def reached(b, years, year):
    """Attained the age on or before the last day of the qualifying week."""
    return b + years * 10_000 <= LAST[year]


def person(r, year):
    kind = r.random()
    if kind < 0.35:  # birthdays round the qualifying week
        md = r.choice([915, 917, 918, 919, 923, 924, 925, 926, 927, 930, 1001, 1005, 1006])
        b = (year - r.choice([66, 80])) * 10_000 + md
    else:
        b = (year - r.choice([25, 45, 63, 67, 72, 78, 79, 81, 84, 90])) * 10_000 + r.choice([101, 415, 720])
    p = born(b, year)
    if r.random() < 0.5:
        p["private_pension_income"] = 25_000
    else:
        if r.random() < 0.3:
            p["esa_income_reported"] = 4_000
        if r.random() < 0.3:
            p["state_pension_reported"] = 7_000
    return p


def draw(r, i, year):
    units = []
    for _ in range(r.choice([1, 2, 2, 3, 4])):
        units.append([person(r, year) for _ in range(r.choice([1, 1, 2]))])
    return {"units": units, "region": NATIONS[i % 5]}


def law(homes, year, on):
    out, amounts, i = [], [], 0
    for home in homes:
        rec, ppl = [], []
        for unit in home["units"]:
            idx = list(range(i, i + len(unit)))
            i += len(unit)
            for me, p in zip(idx, unit):
                b = p["date_of_birth"]
                q = [x for x in idx if x != me]
                qp = [x for x in unit if x is not p]
                ppl.append(me)
                if not reached(b, 66, year):
                    continue
                if q and reached(qp[0]["date_of_birth"], 66, year) and on[q[0]] and not on[me]:
                    continue
                rec.append((me, reached(b, 80, year), bool(q) and reached(qp[0]["date_of_birth"], 80, year)))
        got = {}
        for me, old, qold in rec:
            others = [o for m, o, _ in rec if m != me]
            if on[me] or not others:
                got[me] = (300, 600) if old or qold else (200, 500)
            elif old:
                got[me] = (150, 300) if any(others) else (200, 350)
            else:
                got[me] = (100, 250)
        amounts += [got.get(m, (0, 0)) for m in ppl]
    return np.array(amounts, float)


def test_birth_dates_and_entered_awards():
    lines = []
    for year in (2022, 2023):
        r = random.Random(77 + year)
        homes = [draw(r, i, year) for i in range(500)]
        sim = build(homes, year)
        on = sum(np.asarray(sim.calculate(v, year)) > 0 for v in
                 ["is_on_pension_credit", "is_on_income_based_jsa", "is_on_income_related_esa"]) > 0
        a = law(homes, year, on)
        hh = np.concatenate([[k] * sum(map(len, x["units"])) for k, x in enumerate(homes)])
        wf = np.asarray(sim.calculate("winter_fuel_payment", year), float)
        s = strand(sim, year)
        e = each(sim, year)
        due = np.bincount(hh, a[:, 1] - a[:, 0])
        off = np.where(abs(due - s) > 0.5)[0]
        lines.append(f"{year}: persons {len(wf)} paid {int((wf > 0).sum())} base-off {int((abs(wf - a[:, 0]) > .5).sum())} "
                     f"homes-off {len(off)} persons-off {None if e is None else int((abs(e - a[:, 1] + a[:, 0]) > .5).sum())} "
                     f"homes that lose over one 300: {int((s < 300 * (np.bincount(hh, wf) > 0) - .5).sum())} "
                     f"nations off {Counter(NATIONS[k % 5] for k in off)}")
        for k in off[:4]:
            lines.append(f"  home {k} due {due[k]} got {s[k]} {homes[k]['units']} wf {wf[hh == k]} law {a[hh == k].tolist()} on {on[hh == k]}")
        # the same awards entered for each person, with every other fact kept
        i = 0
        again = []
        for home in homes:
            units = []
            for unit in home["units"]:
                units.append([{**p, "winter_fuel_payment": float(wf[i + j])} for j, p in enumerate(unit)])
                i += len(unit)
            again.append({**home, "units": units})
        s2 = strand(build(again, year), year)
        d = np.where(abs(s2 - s) > 0.5)[0]
        lines.append(f"  entered awards differ in {len(d)} homes")
        for k in d[:3]:
            lines.append(f"    home {k}: {s[k]} -> {s2[k]} {homes[k]['units']} wf {wf[hh == k]}")
        # and with incomes changed so that annual receipt says something else
        other = [{**h, "units": [[{k: v for k, v in p.items() if k in ("age", "date_of_birth", "winter_fuel_payment")}
                                  | {"private_pension_income": 25_000 * (n % 2)} for p in u] for u in h["units"]]}
                 for n, h in enumerate(again)]
        s3 = strand(build(other, year), year)
        d = np.where(abs(s3 - s) > 0.5)[0]
        lines.append(f"  entered awards, other receipt: differ in {len(d)} homes")
        for k in d[:3]:
            lines.append(f"    home {k}: {s[k]} -> {s3[k]} {homes[k]['units']} wf {wf[hh == k]}")
    pytest.fail("\n".join(lines))


def test_grown_child_in_the_family():
    lines = []
    for year in (2022, 2023):
        homes = [{"units": u} for u in (
            [[{"age": 90}, {"age": 30, "employment_income": 20_000}]],
            [[{"age": 70, "private_pension_income": 25_000}, {"age": 45}]],
            [[{"age": 70}, {"age": 72}, {"age": 45}]],
            [[{"age": 95}, {"age": 68}]],
            [[{"age": 70}], [{"age": 72}, {"age": 71}], [{"age": 30}, {"age": 5}]],
        )]
        sim = build(homes, year)
        lines.append(f"{year} wf {np.asarray(sim.calculate('winter_fuel_payment', year)).tolist()} {show(sim, year)}")
    pytest.fail("\n".join(lines))


def show(sim, year):
    try:
        s = strand(sim, year)
        e = each(sim, year)
        return f"{np.round(s, 2).tolist()} each={None if e is None else np.round(e, 2).tolist()}"
    except Exception as x:
        return "ERROR " + repr(x)[:150]



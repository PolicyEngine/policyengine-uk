"""Throwaway homes drawn for a check. Prints its results; never for merging."""

import base64
import json
import random
import zlib

import numpy as np
import pytest

YEARS = tuple(range(2015, 2027))
AREAS = {
    "LEEDS": "YORKSHIRE",
    "SWANSEA": "WALES",
    "LOTHIAN": "SCOTLAND",
    "NORTH_WEST_NI": "NORTHERN_IRELAND",
}
HCC = {2015: 69.37, 2016: 69.37, 2017: 70.06, 2018: 72.16, 2019: 73.89}
HCC |= {2020: 75.15, 2021: 75.53, 2022: 77.87, 2023: 85.73, 2024: 91.47}
HCC |= {2025: 93.02, 2026: 96.55}
# Some published monthly rates, only to put rents a penny either side of them.
EDGES = {"LEEDS": (347.62, 675.0, 775.0), "SWANSEA": (375.0, 525.0, 550.0)}
EDGES |= {"LOTHIAN": (475.0, 750.0, 970.0), "NORTH_WEST_NI": (383.29, 431.18, 513.61)}
KINDS = ["two"] * 9 + ["three"] * 3 + ["solo"] * 2 + ["lodger"] * 2
KINDS += ["owner"] + ["pays"] * 6


def make(count=480, seed=90917):
    r = random.Random(seed)
    homes = []
    for n in range(count):
        year = YEARS[n % 12]
        area = list(AREAS)[(n // 12) % 4]
        ni = area == "NORTH_WEST_NI"
        kind = r.choice(KINDS)
        names = {
            "two": ["a", "b"],
            "three": ["a", "b", "c"],
            "solo": ["a"],
            "lodger": ["a", "l"],
            "owner": ["a", "l"],
            "pays": ["a", "b"],
        }[kind]
        order = names[:]
        r.shuffle(order)
        social = kind in ("two", "three", "solo") and (
            r.random() < 0.2 or (ni and year < 2024)
        )
        if ni and year < 2024 and not social:
            kind, names, order, social = "two", ["a", "b"], ["b", "a"], True
        fams = {}
        for f in names:
            couple = r.random() < 0.25
            ages = [r.choice([18, 21, 22, 27, 34, 35, 36, 52] + [71] * (not couple))]
            if couple:
                ages.append(r.choice([17, 20, 25, 34, 35, 50]))
            kids = []
            if r.random() < 0.3 and max(ages) >= 34:
                for _ in range(r.choice([1, 1, 2, 3])):
                    kids.append([r.choice([4, 5, 9, 10, 15, 16, 17]), r.random() < 0.5])
            special = None
            if max(ages) >= 27 and r.random() < 0.12:
                special = r.choice(["foster", "foster16", "adopted"])
            fams[f] = dict(
                ages=ages,
                pip=r.random() < 0.12,
                care=r.random() < 0.3,
                kids=kids,
                special=special,
                claims=r.random() < 0.85,
                takes=r.random() < 0.93,
                temp=r.random() < 0.04,
                barred=False,
                earns=r.choice([0, 0, 0, -500, 8_000, 30_000]),
            )
            x = fams[f]
            if year in (2016, 2017, 2018) and not (couple or kids or special):
                if ages[0] < 22 and not x["pip"]:
                    x["barred"] = r.random() < 0.7
        groups = []
        for _ in range(r.choice([0, 1, 1, 1, 2, 2, 3])):
            where = r.choice(names + [None])
            shape = r.choice(["one"] * 5 + ["couple", "parent", "parent"])
            if (
                shape == "parent"
                and where
                and (fams[where]["kids"] or fams[where]["special"])
            ):
                shape = "one"
            if shape == "parent" and any(
                g["where"] == where and where and g["shape"] != "one" for g in groups
            ):
                shape = "one"
            g = dict(where=where, shape=shape, kids=[], parent=None)
            g["ages"] = [r.choice([18, 20, 21, 26, 44, 70])]
            if shape == "couple":
                g["ages"].append(r.choice([20, 21, 30]))
            if shape == "parent":
                g["ages"] = [r.choice([20, 21, 38])]
                for _ in range(r.choice([1, 1, 2])):
                    ages = [2, 4, 5, 9, 10, 15] + [16] * (g["ages"][0] == 38)
                    g["kids"].append([r.choice(ages), r.random() < 0.5])
            g["exempt"] = r.choice([None] * 6 + ["pip", "carer", "pc", "dla"])
            g["care"] = g["exempt"] == "pip" and r.random() < 0.5
            g["history"] = r.choice([None, None, "H", "O"])
            g["away"] = shape == "one" and g["ages"][0] < 44 and r.random() < 0.15
            if g["away"]:
                g["exempt"], g["care"] = None, False
                renters = [f for f in names if f in "abc" and kind != "owner"]
                g["parent"] = where or (r.choice(renters) if renters else None)
                if where is None:
                    if not renters or kind == "three" and g["parent"] != "a":
                        g["away"] = False
                    else:
                        g["history"] = "H" if g["parent"] == "a" else "O"
            g["claims"] = where is None and r.random() < 0.4
            g["rel"] = None
            if kind in ("pays", "lodger", "owner") and shape != "parent":
                g["rel"] = r.choice(
                    [None, "PARENT", "CLOSE_RELATIVE", "NOT_CLOSE_RELATIVE"]
                )
            g["entered"] = None
            if shape != "parent" and r.random() < 0.12:
                r.choice([-1, 0, 1, 2, 99])
            groups.append(g)
        people = {f: len(fams[f]["ages"]) for f in names if f != "l"}
        if kind == "owner":
            rent = 0
        else:
            f = r.choice(list(people))
            top = r.choice([*EDGES[area], HCC[year], 2 * HCC[year], None, None])
            if top is None:
                share = r.choice([0, 1_800, 5_000.5, 9_999.99, 22_000])
            else:
                share = round(top * 12 + r.choice([-0.01, 0, 0.01]), 2)
            rent = round(share * sum(people.values()) / people[f], 2)
        homes.append(
            dict(year=year, area=area, kind=kind, order=order, social=social, fams=fams)
            | dict(groups=groups, rent=rent)
            | dict(
                pay=round(r.choice([0, 900.0, HCC[year] * 12 + 0.01, 4_000, 9_000]), 2)
            )
            | dict(by_share=kind in ("two", "three") and r.random() < 0.3)
            | dict(rooms=r.choice([1, 2, 3, 4, 5]) if social and kind == "solo" else 0)
        )
        if ni:
            homes[-1]["rooms"] = 0
        if kind == "lodger" or kind == "owner":
            homes[-1]["pay"] = max(homes[-1]["pay"], 900.0)
    return homes


def situation(homes, year, known, by_share):
    people, units, places = {}, {}, {}

    def y(**values):
        return {k: {year: v} for k, v in values.items() if k in known}

    for n, h in enumerate(homes):
        if h["year"] != year or h["by_share"] != by_share:
            continue
        everyone, unit_of = [], {}

        def add(unit, name, age, **values):
            qyp = values.pop("qyp", False)
            people[name] = y(
                age=age,
                current_education="UPPER_SECONDARY"
                if qyp
                else "NOT_IN_EDUCATION"
                if age >= 16
                else "PRIMARY",
                is_qualifying_young_person_for_universal_credit=qyp,
                **values,
            )
            everyone.append(name)
            unit_of.setdefault(unit, []).append(name)

        def child(unit, name, age, boy, **values):
            values = dict(is_claimant_or_partner=False, is_parent=False) | values
            values.setdefault("qyp", age >= 16)
            add(unit, name, age, gender="MALE" if boy else "FEMALE", **values)

        for f in h["order"]:
            x = h["fams"][f]
            u = f"h{n}{f}"
            for i, age in enumerate(x["ages"]):
                values = dict(
                    is_claimant_or_partner=True,
                    is_household_head=f == "a" and i == 0,
                    is_parent=bool(x["kids"] or x["special"]),
                )
                if i == 0:
                    e = x["earns"]
                    values[
                        "employment_income" if e > 0 else "self_employment_income"
                    ] = e
                if x["pip"] and i == 0:
                    values["pip_dl_category"] = "STANDARD"
                    values["has_non_resident_overnight_carer"] = x["care"]
                if i == 0 and (f == "l" or (f == "b" and h["kind"] == "pays")):
                    values["rent_paid_as_lodger"] = h["pay"]
                    values["householder_rent_agreement_type"] = "COMMERCIAL"
                add(u, f"{u}{i}", age, **values)
            for i, (age, boy) in enumerate(x["kids"]):
                child(u, f"{u}k{i}", age, boy)
            if x["special"] == "foster":
                child(u, f"{u}s", 9, True, is_looked_after_by_local_authority=True)
            if x["special"] == "foster16":
                child(
                    u,
                    f"{u}s",
                    16,
                    True,
                    qyp=False,
                    is_looked_after_by_local_authority=True,
                )
            if x["special"] == "adopted":
                child(
                    u,
                    f"{u}s",
                    9,
                    True,
                    is_looked_after_by_local_authority=False,
                    is_placed_for_adoption=True,
                )
        for j, g in enumerate(h["groups"]):
            alone = g["where"] is None
            u = f"h{n}x{j}" if alone else f"h{n}{g['where']}"
            for i, age in enumerate(g["ages"]):
                values = dict(is_parent=bool(g["kids"]))
                if not alone:
                    values["is_claimant_or_partner"] = False
                if g["exempt"] == "pip" and i == 0:
                    values["pip_dl_category"] = "STANDARD"
                    values["has_non_resident_overnight_carer"] = g["care"]
                if g["exempt"] == "dla" and i == 0:
                    values["dla_sc_category"] = "MIDDLE"
                if g["exempt"] == "carer" and i == 0:
                    values["receives_carer_benefit"] = True
                if g["exempt"] == "pc" and i == 0:
                    values["pension_credit_reported"] = 1_000
                if g["away"]:
                    values["is_away_on_armed_forces_operations"] = True
                if g["rel"]:
                    values["householder_relationship"] = g["rel"]
                if g["entered"] is not None:
                    values["uc_non_dependant_claim"] = g["entered"]
                if g["history"]:
                    values["uc_non_dependant_first_treated_by"] = {
                        "H": "HOUSEHOLD_HEAD_FAMILY",
                        "O": "OTHER_JOINT_OCCUPIERS",
                    }[g["history"]]
                add(u, f"h{n}x{j}{i}", age, **values)
            for i, (age, boy) in enumerate(g["kids"]):
                more = {}
                if g["where"] == "a":
                    more["householder_relationship"] = "NOT_CLOSE_RELATIVE"
                child(u, f"h{n}x{j}k{i}", age, boy, **more)
        for u, members in unit_of.items():
            f = u.split("x")[0][-1]
            if "x" in u:
                g = h["groups"][int(u.split("x")[1])]
                values = dict(claims_universal_credit=g["claims"])
                values["would_claim_uc_housing_costs_element"] = True
            else:
                x = h["fams"][f]
                values = dict(
                    claims_universal_credit=x["claims"],
                    would_claim_uc_housing_costs_element=x["takes"],
                    in_specified_or_temporary_accommodation=x["temp"],
                )
                if x["barred"]:
                    values["uc_young_adult_housing_costs_excluded"] = True
                if h["by_share"]:
                    heads = {k: len(v["ages"]) for k, v in h["fams"].items()}
                    values["share_of_household_rent"] = heads[f] / sum(heads.values())
                elif f in "bc":
                    values["liable_for_share_of_household_rent"] = True
            values["uc_non_dep_receives_pension_credit"] = False
            units[u] = dict(members=members, **y(**values))
        tenure = "RENT_FROM_HA" if h["social"] else "RENT_PRIVATELY"
        if h["kind"] == "owner":
            tenure = "OWNED_OUTRIGHT"
        places[f"h{n}"] = dict(
            members=everyone,
            **y(
                rent=h["rent"],
                tenure_type=tenure,
                brma=h["area"],
                region=AREAS[h["area"]],
                num_bedrooms=h["rooms"],
            ),
        )
    return dict(people=people, benunits=units, households=places)


COLUMNS = (
    "uc_housing_costs_element",
    "universal_credit",
    "is_uc_eligible",
    "housing_benefit",
    "benefit_cap_reduction",
)


def report(results):
    raw = json.dumps(list(results.values()), separators=(",", ":")).encode()
    text = base64.b64encode(zlib.compress(raw, 9)).decode()
    cut = range(0, len(text), 370)
    return "RESULTS\n" + "\n".join(
        f"@{i:03d}{text[j : j + 370]}" for i, j in enumerate(cut)
    )


def test_homes():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    homes, results = make(), {}
    for year, by_share in [(y, s) for y in YEARS for s in (False, True)]:
        data = situation(homes, year, system.variables, by_share)
        sim = Simulation(situation=data)
        columns = [np.asarray(sim.calculate(v, year), dtype=float) for v in COLUMNS]
        net = np.asarray(sim.calculate("household_net_income", year), dtype=float)
        for i, unit in enumerate(data["benunits"]):
            if "x" not in unit:
                results[unit[1:]] = [round(float(c[i]) * 100) for c in columns]
        for i, home in enumerate(data["households"]):
            results[home[1:]] = round(float(net[i]) * 100)
    pytest.fail(report(results), pytrace=False)

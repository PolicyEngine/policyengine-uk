"""Made-up homes for one comparison with Schedule 4. Prints its results."""

import base64
import json
import random
import zlib

import numpy as np
import pytest

YEARS = (2017, 2018, 2020, 2024, 2025, 2026)
AREAS = {
    "MAIDSTONE": "SOUTH_EAST",
    "CARDIFF": "WALES",
    "GREATER_GLASGOW": "SCOTLAND",
    "BELFAST": "NORTHERN_IRELAND",
}
KINDS = ["joint"]


def make(count=240, seed=92):
    r = random.Random(seed)
    homes = []
    for n in range(count):
        year = YEARS[n % 6]
        area = list(AREAS)[(n // 6) % 4]
        kind = r.choice(KINDS)
        early_ni = area == "BELFAST" and year < 2020
        names = {
            "joint": ["a", "b"],
            "three": ["a", "b", "c"],
            "lodger": ["a", "l"],
            "solo": ["a"],
            "apart": ["a", "b"],
        }[kind]
        council = kind in ("joint", "three", "solo") and r.random() < 0.25
        fams = {}
        for f in names:
            age = r.choice([19, 21, 22, 29, 34, 35, 48])
            fams[f] = dict(
                age=age,
                pip=r.random() < 0.1,
                claims=r.random() < (0.5 if f == "a" else 0.9),
                takes=r.random() < 0.92,
                barred=year in (2017, 2018) and r.random() < 0.5,
                rent=1_200
                if early_ni
                else r.choice([1_200, 4_000] if f == "l" else [1_200, 6_000, 20_000]),
                child=None,
            )
        if kind in ("joint", "three"):
            for f in names:
                fams[f]["rent"] = fams["a"]["rent"]
        adults = []
        for _ in range(1 if r.random() < 0.7 else 2):
            where = r.choice(names + [None])
            kid = r.random() < 0.2
            away = not kid and r.random() < 0.2
            history = r.choice([None, None, "H", "O"])
            parent = None
            if away:
                if kind == "apart":
                    where = where or "b"
                parent = where or r.choice([f for f in names if f in "ab"])
                if where is None:
                    history = "H" if parent == "a" else "O"
            adults.append(
                dict(
                    age=r.choice([19, 20, 21, 25, 45]),
                    pip=r.random() < 0.12,
                    where=where,
                    kid=(r.choice([3, 4, 5, 7, 12]), r.random() < 0.5) if kid else None,
                    away=away,
                    parent=parent,
                    history=history,
                    rel=None if away else r.choice([None, None, "PARENT", "NOT_CLOSE_RELATIVE"]),
                )
            )
        for f in names:
            if fams[f]["age"] > 28 and r.random() < 0.2:
                if not any(x["where"] == f and x["kid"] for x in adults):
                    fams[f]["child"] = (r.choice([7, 9, 10, 12]), r.random() < 0.5)
        rooms = r.choice([0, 1, 2, 3, 4]) if council and kind == "solo" else 0
        homes.append(
            dict(year=year, area=area, kind=kind, council=council, fams=fams)
            | dict(adults=adults, rooms=rooms, pays=r.choice([600, 1_000, 4_000]))
        )
    return homes


def situation(homes, year, known, apart):
    people, units, places = {}, {}, {}

    def y(**values):
        return {k: {year: v} for k, v in values.items() if k in known}

    for n, h in enumerate(homes):
        if h["year"] != year or (h["kind"] == "apart") != apart:
            continue
        everyone = []

        def add(name, **values):
            people[name] = y(
                current_education="NOT_IN_EDUCATION"
                if values["age"] >= 16
                else "PRIMARY",
                **values,
            )
            everyone.append(name)
            return name

        for f, x in h["fams"].items():
            values = dict(
                age=x["age"],
                is_claimant_or_partner=True,
                is_household_head=f == "a",
                is_parent=bool(x["child"]),
            )
            if x["pip"]:
                values["pip_dl_category"] = "STANDARD"
            if f == "b":
                values["rent_paid_as_lodger"] = h["pays"]
                values["householder_rent_agreement_type"] = "COMMERCIAL"
            if f == "l":
                values["rent_paid_as_lodger"] = x["rent"]
            members = [add(f"h{n}{f}", **values)]
            if x["child"]:
                age, male = x["child"]
                members.append(
                    add(
                        f"h{n}{f}k",
                        age=age,
                        gender="MALE" if male else "FEMALE",
                        is_claimant_or_partner=False,
                        is_parent=False,
                    )
                )
            unit = dict(
                is_uc_eligible=True,
                claims_universal_credit=x["claims"],
                would_claim_uc_housing_costs_element=x["takes"],
                uc_non_dep_receives_pension_credit=False,
            )
            if x["barred"]:
                unit["uc_young_adult_housing_costs_excluded"] = True
            if f in "bc" and h["kind"] != "apart":
                unit["liable_for_share_of_household_rent"] = True
            if h["kind"] == "apart":
                unit["benunit_rent"] = x["rent"]
                unit["liable_for_share_of_household_rent"] = False
            units[f"h{n}{f}"] = dict(members=members, **y(**unit))
        for i, x in enumerate(h["adults"]):
            values = dict(age=x["age"], is_claimant_or_partner=x["where"] is None)
            if x["pip"]:
                values["pip_dl_category"] = "STANDARD"
            if x["away"]:
                values["is_away_on_armed_forces_operations"] = True
            if x["history"]:
                values["uc_non_dependant_first_treated_by"] = {
                    "H": "HOUSEHOLD_HEAD_FAMILY",
                    "O": "OTHER_JOINT_OCCUPIERS",
                }[x["history"]]
            values["is_parent"] = bool(x["kid"])
            if x["rel"]:
                values["householder_relationship"] = x["rel"]
            members = [add(f"h{n}x{i}", **values)]
            if x["kid"]:
                age, male = x["kid"]
                kid = dict(age=age, gender="MALE" if male else "FEMALE")
                if x["where"] == "a":
                    kid["householder_relationship"] = "NOT_CLOSE_RELATIVE"
                members.append(
                    add(
                        f"h{n}x{i}k",
                        is_claimant_or_partner=False,
                        is_parent=False,
                        **kid,
                    )
                )
            if x["where"]:
                units[f"h{n}{x['where']}"]["members"] += members
            else:
                units[f"h{n}x{i}"] = dict(
                    members=members,
                    **y(
                        is_uc_eligible=False,
                        claims_universal_credit=False,
                        uc_non_dep_receives_pension_credit=False,
                    ),
                )
        rents = [x["rent"] for f, x in h["fams"].items() if f != "l"]
        places[f"h{n}"] = dict(
            members=everyone,
            **y(
                rent=rents[0] if h["kind"] == "apart" else sum(rents),
                tenure_type="RENT_FROM_COUNCIL" if h["council"] else "RENT_PRIVATELY",
                brma=h["area"],
                region=AREAS[h["area"]],
                num_bedrooms=h["rooms"],
            ),
        )
    return dict(people=people, benunits=units, households=places)


def test_homes_that_pay():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    homes, results = make(), {}
    for year, apart in ((y, a) for y in YEARS for a in (False, True)):
        data = situation(homes, year, system.variables, apart)
        sim = Simulation(situation=data)
        columns = [
            np.asarray(sim.calculate(v, year), dtype=float)
            for v in (
                "uc_housing_costs_element",
                "LHA_allowed_bedrooms",
                "uc_non_dep_deductions",
            )
        ]
        for i, unit in enumerate(data["benunits"]):
            if "x" not in unit:
                results[unit] = [
                    round(float(columns[0][i]) * 100),
                    int(columns[1][i]),
                    round(float(columns[2][i]) * 100),
                ]
    raw = json.dumps(list(results.items()), separators=(",", ":")).encode()
    text = base64.b64encode(zlib.compress(raw, 9)).decode()
    lines = [
        f"@{i:03d}{text[j : j + 370]}" for i, j in enumerate(range(0, len(text), 370))
    ]
    pytest.fail("RESULTS\n" + "\n".join(lines), pytrace=False)

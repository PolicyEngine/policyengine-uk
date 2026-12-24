"""Throwaway: drawn families against the schemes' words, with no model helper."""

import random

import numpy as np
import pytest

from policyengine_uk import Simulation

WEEKLY = {
    2015: 66.90, 2016: 66.90, 2017: 66.90, 2018: 66.90, 2019: 66.90, 2020: 68.27,
    2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66, 2026: 87.88,
}  # fmt: skip
FLAGS = ("multiple_birth", "adoption", "non_parental_caring", "non_consensual_conception")


def age_on_6_october(dob, year):
    return year - dob // 10_000 - (dob % 10_000 > 1006)


def draw_child(rng, year):
    kind = rng.choices(
        ["young", "placed", "looked_after", "left18", "school17", "extension17"],
        [10, 2, 1, 2, 1, 1],
    )[0]
    flags = set()
    if kind in ("left18", "school17", "extension17"):
        back = 18 if kind == "left18" else 17
        return {"kind": kind, "dob": (year - back) * 10_000 + 115, "flags": flags}
    days = [
        y * 10_000 + m * 100 + d
        for y in range(year - 15, year + 1)
        for m in range(1, 13)
        for d in (1, 5, 6, 20)
    ]
    days = [d for d in days if 0 <= age_on_6_october(d, year) < 16]
    near = [d for d in (20170401, 20170402, 20170405, 20170406) if d in days or
            0 <= age_on_6_october(d, year) < 16]
    after = [d for d in days if d >= 20170406]
    pools = [p for p in (days, near, after, after) if p]
    dob = rng.choice(rng.choice(pools))
    for flag in FLAGS[1:]:
        if rng.random() < 0.08:
            flags.add(flag)
    return {"kind": kind, "dob": dob, "flags": flags}


def draw_family(rng, year):
    children = [draw_child(rng, year) for _ in range(rng.choice([1, 2, 3, 3, 4, 4, 5]))]
    if rng.random() < 0.25:
        dob = next((c["dob"] for c in children if c["kind"] == "young"), None)
        if dob:
            children.append(
                {"kind": "young", "dob": dob, "flags": {"multiple_birth"}}
            )
    rng.shuffle(children)
    return {
        "council": rng.choice(["NEWHAM", "NEWHAM", "KINGSTON_UPON_THAMES", "MERTON"]),
        "partner": rng.random() < 0.4,
        "other_family": rng.random() < 0.3,
        "children": children,
    }


def expected_count(family, year):
    children = family["children"]
    ctr = [c for c in children if c["kind"] in ("young", "left18", "school17")]
    ctc = [c for c in children if c["kind"] in ("young", "placed", "school17", "extension17")]
    if family["council"] == "MERTON":
        return len(ctr)
    if family["council"] == "KINGSTON_UPON_THAMES":
        if year < 2017:
            return len(ctr)
        oldest_first = sorted(ctr, key=lambda c: c["dob"])
        return sum(i < 2 or c["dob"] <= 20170401 for i, c in enumerate(oldest_first))
    if year < 2017 or year >= 2026:
        return len(ctr)
    order = sorted(ctc, key=lambda c: (c["dob"], bool(c["flags"])))
    count = 0
    for c in ctr:
        if c["dob"] < 20170406 or len(ctr) - 1 <= 1:
            count += 1
            continue
        place = next((i for i, o in enumerate(order) if o is c), None)
        if place is None:
            continue
        others = [o for o in ctc if o is not c]
        not_cared_for = [
            o for o in others if not o["flags"] & {"adoption", "non_parental_caring"}
        ]
        count += (
            place < 2
            or bool(c["flags"])
            or (year >= 2019 and len(not_cared_for) <= 1)
        )
    return count


def situation(families, year):
    data = {"people": {}, "benunits": {}, "households": {}}
    for i, family in enumerate(families):
        members = [f"a{i}"]
        data["people"][f"a{i}"] = {"age": {year: 45}, "is_parent": {year: True}}
        if family["partner"]:
            members.append(f"b{i}")
            data["people"][f"b{i}"] = {"age": {year: 44}, "is_parent": {year: True}}
        for j, c in enumerate(family["children"]):
            person = {
                "age": {year: age_on_6_october(c["dob"], year)},
                "date_of_birth": {year: c["dob"]},
            }
            for flag in c["flags"]:
                person[f"child_limit_{flag}_exception"] = {year: True}
            if c["kind"] == "placed":
                person["is_placed_for_adoption"] = {year: True}
            if c["kind"] == "looked_after":
                person["is_looked_after_by_local_authority"] = {year: True}
            if c["kind"] == "left18":
                person["current_education"] = {year: "NOT_IN_EDUCATION"}
                person["is_before_child_benefit_terminal_date"] = {year: True}
            if c["kind"] == "extension17":
                person["current_education"] = {year: "NOT_IN_EDUCATION"}
                person["is_in_child_tax_credit_extension_period"] = {year: True}
            if c["kind"] == "school17":
                person["current_education"] = {year: "UPPER_SECONDARY"}
                person["age_started_or_accepted_current_education_or_training"] = {year: 16}
            data["people"][f"c{i}_{j}"] = person
            members.append(f"c{i}_{j}")
        data["benunits"][f"f{i}"] = {"members": members, "would_claim_uc": {year: False}}
        home = list(members)
        if family["other_family"]:
            data["people"][f"x{i}"] = {"age": {year: 30}}
            data["people"][f"y{i}"] = {"age": {year: 6}}
            data["people"][f"z{i}"] = {"age": {year: 0}}
            other = [f"x{i}", f"y{i}", f"z{i}"]
            data["benunits"][f"g{i}"] = {"members": other, "would_claim_uc": {year: False}}
            home += other
        data["households"][f"h{i}"] = {
            "members": home,
            "region": {year: "LONDON"},
            "local_authority": {year: family["council"]},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "council_tax": {year: 2_000},
            "savings": {year: 0},
        }
    return data


@pytest.mark.parametrize("year", sorted(WEEKLY))
def test_drawn(year):
    rng = random.Random(year + 77_000)
    families = [draw_family(rng, year) for _ in range(500)]
    simulation = Simulation(situation=situation(families, year))
    got = np.asarray(
        simulation.calculate("council_tax_reduction_local_working_age_child_amounts", year)
    )
    names = [n for i, f in enumerate(families) for n in ([i, None] if f["other_family"] else [i])]
    assert len(names) == len(got)
    premium_years = {"MERTON": 2016, "KINGSTON_UPON_THAMES": 2016, "NEWHAM": 2016}
    wrong = []
    for name, value in zip(names, got):
        if name is None:
            continue
        family = families[name]
        in_family = any(c["kind"] in ("young", "left18", "school17") for c in family["children"])
        premium = 17.45 * in_family * (year <= premium_years[family["council"]])
        want = 52 * (expected_count(family, year) * WEEKLY[year] + premium)
        if abs(want - value) > 0.02:
            wrong.append((family, want, float(value)))
    councils = {c: sum(w[0]["council"] == c for w in wrong) for c in premium_years}
    more = sum(w[1] > w[2] for w in wrong)
    assert not wrong, (
        f"{year}: {len(wrong)} of {len(families)} differ, {councils}, "
        f"rule above model in {more}; first {wrong[:3]}"
    )

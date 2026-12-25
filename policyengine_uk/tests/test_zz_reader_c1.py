"""Throwaway reader table: social rent, care rooms and money. Not for merging."""

import base64
import json
import zlib
from random import Random

import pytest

from policyengine_uk import Simulation

HB, UC = "housing_benefit_entitlement", "uc_housing_costs_element"


def rooms_children(children):
    if not children:
        return 0
    (age, male), *rest = children
    best = 1 + rooms_children(rest)
    for i, (a, m) in enumerate(rest):
        if m == male or max(a, age) < 10:
            best = min(best, 1 + rooms_children(rest[:i] + rest[i + 1 :]))
    return best


NAMES = {
    "care": "meets_lha_overnight_care_condition",
    "own": "is_child_who_cannot_share_bedroom",
    "apart": "is_member_of_couple_who_cannot_share_bedroom",
    "foster": "is_looked_after_child",
}


def care_home(r, year):
    """Two groups at most, joint tenants or one tenant and a grown-up child."""
    joint = r.random() < 0.5
    other = joint or r.random() < 0.4
    people, rooms, kids = [], 0, []
    carers, need = 0, {"tenant": False, "other": False, "home": False}
    for g in ("a", "b")[: 1 + other]:
        couple = r.random() < 0.5
        apart = couple and year >= 2018 and r.random() < 0.3
        tenant = g == "a" or joint
        rooms += 1 + apart
        for n in range(1 + couple):
            care = r.random() < 0.15
            people.append((g, dict(age=40 - n if tenant else 25 - n, role=True, head=(g == "a" and n == 0), care=care, apart=apart and n == 0)))
            if care:
                need["home" if not tenant else "tenant" if g == "a" else "other"] = True
        for _ in range(r.choice([0, 1, 2])):
            a, m, own, care = r.randint(0, 15), r.random() < 0.5, r.random() < 0.2, r.random() < 0.1
            people.append((g, dict(age=a, male=m, own=own, care=care)))
            if own:
                rooms += 1
            else:
                kids.append((a, m))
            if care:
                need["home"] = True
        if tenant and r.random() < 0.15:
            people.append((g, dict(age=7, male=True, foster=True)))
            carers += 1
    base = rooms + carers + rooms_children(kids)
    return joint, people, base, need


def situation(homes, year, reverse):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (joint, people, _, _, rooms) in enumerate(homes):
        members, ids = {}, []
        for j, (g, p) in (list(enumerate(people))[::-1] if reverse else enumerate(people)):
            facts = {"age": p["age"], "is_male": p.get("male", False), "is_claimant_or_partner": bool(p.get("role")), "is_household_head": bool(p.get("head"))}
            facts.update({NAMES[k]: bool(p.get(k)) for k in NAMES})
            s["people"][f"p{i}_{j}"] = {k: {year: v} for k, v in facts.items()}
            ids.append(f"p{i}_{j}")
            members.setdefault(g, []).append(f"p{i}_{j}")
        for g in sorted(members):
            s["benunits"][f"{g}{i}"] = {
                "members": members[g],
                "liable_for_share_of_household_rent": {year: g == "b" and joint},
                "housing_benefit_applicable_income": {year: 0},
                "housing_benefit_non_dep_deductions": {year: 0},
            }
        s["households"][f"h{i}"] = {"members": ids, "rent": {year: 10_000}, "num_bedrooms": {year: rooms}, "tenure_type": {year: "RENT_FROM_HA"}, "region": {year: "NORTH_WEST"}}
    return s


def test_care_rooms():
    bad, n, cut = [], 0, 0
    for year in (2015, 2016, 2018, 2021, 2024, 2026):
        r = Random(77 + year)
        homes = []
        for _ in range(150):
            joint, people, base, need = care_home(r, year)
            homes.append((joint, people, base, need, r.randint(1, 8)))
        for reverse in (False, True):
            s = situation(homes, year, reverse)
            sim = Simulation(situation=s)
            got = dict(zip(s["benunits"], sim.calculate(HB, year)))
            for i, (joint, people, base, need, rooms) in enumerate(homes):
                if year >= 2018:
                    care = (need["tenant"] or need["home"]) + need["other"]
                    care_b = (need["other"] or need["home"]) + need["tenant"]
                else:
                    care = care_b = need["tenant"] + need["other"]
                for g, extra in (("a", care), ("b", care_b)):
                    if g == "b" and not joint:
                        continue
                    spare = rooms - base - extra
                    share = share_of(joint, people, g)
                    want = 10_000 * share * (1 if spare <= 0 else 0.86 if spare == 1 else 0.75)
                    n += 1
                    cut += spare > 0
                    if abs(want - got[f"{g}{i}"]) > 0.02:
                        bad.append((year, i, g, reverse, joint, rooms, base, extra, round(want, 2), round(float(got[f"{g}{i}"]), 2)))
    pytest.fail(f"CARE checked {n} with a cut {cut} bad {len(bad)}\n" + "\n".join(map(str, bad[:34])), pytrace=False)


def share_of(joint, people, g):
    if not joint:
        return 1
    count = {"a": 0, "b": 0}
    for k, p in people:
        count[k] += bool(p.get("role"))
    return count[g] / (count["a"] + count["b"])


MONEY = ["universal_credit", "housing_benefit", "household_net_income", "household_benefits", "benefit_cap_reduction", "council_tax_benefit"]


@pytest.mark.parametrize("part", range(3))
def test_money(part):
    rows = []
    for year in range(2015 + part, 2031, 3):
        r = Random(4000 + year)
        s = {"people": {}, "benunits": {}, "households": {}}
        info = []
        for i in range(130):
            age = r.choice([19, 28, 45, 63, 72])
            legacy = r.random() < 0.4
            ids = [f"a{i}"]
            s["people"][ids[0]] = {"age": {year: age}, "employment_income": {year: r.choice([0, 0, 6000, 15000, 24000])}, "self_employment_income": {year: r.choice([0, 0, -2000, 4000])}, "private_pension_income": {year: r.choice([0, 0, 0, 5000])}, "housing_benefit_reported": {year: 5000 if legacy else 0}, "savings_interest_income": {year: 0}}
            if r.random() < 0.4:
                ids.append(f"b{i}")
                s["people"][f"b{i}"] = {"age": {year: age + 1}, "employment_income": {year: r.choice([0, 9000])}}
            for k in range(r.choice([0, 0, 1, 2, 4])):
                ids.append(f"k{k}_{i}")
                s["people"][ids[-1]] = {"age": {year: r.randint(0, 14)}, "is_claimant_or_partner": {year: False}}
            for x in ids[: 1 + (f"b{i}" in ids)]:
                s["people"][x]["is_claimant_or_partner"] = {year: True}
            s["benunits"][f"u{i}"] = {"members": list(ids), "would_claim_uc": {year: not legacy}}
            region = r.choice(["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
            home = {"members": ids, "rent": {year: r.choice([4000, 6500, 9000, 14000])}, "num_bedrooms": {year: r.choice([0, 1, 2, 3, 4, 5])}, "tenure_type": {year: r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_FROM_HA", "RENT_PRIVATELY"])}, "region": {year: region}}
            s["households"][f"h{i}"] = home
            info.append([year, i, age, len(ids), region[:3], home["tenure_type"][year][5:], home["num_bedrooms"][year], home["rent"][year], legacy])
        sims = [Simulation(situation=s)]
        if "social_rent" in sims[0].tax_benefit_system.parameters.gov.dwp.children:
            zero = {f"gov.dwp.social_rent.{x}": {f"{year}-01-01.{year}-12-31": 0} for x in ("one_spare", "two_or_more_spare")}
            sims.append(Simulation(situation=s, reform=zero))
        for sim in sims:
            vals = [sim.calculate(m, year) for m in MONEY]
            for k, x in enumerate(info):
                x.append([round(float(v[k]), 2) for v in vals])
        rows += info
    import hashlib
    from collections import Counter

    c, lost = Counter(), []
    digest = hashlib.sha256(json.dumps([x[-1] for x in rows]).encode()).hexdigest()[:16]
    plain = hashlib.sha256(json.dumps([x[9] for x in rows]).encode()).hexdigest()[:16]
    for x in rows:
        now, before = x[9], x[-1]
        d = round(now[2] - before[2], 2)
        if now != before:
            c["loses" if d < -0.01 else "gains" if d > 0.01 else "same net", x[4]] += 1
            lost.append((d, x[:9], before, now))
            if x[5] == "RENT_PRIVATELY" or x[4] == "NOR" or not x[6]:
                c["unexpected"] += 1
            if -d > 0.25 * x[7] + 0.02:
                c["more than 25% of rent"] += 1
    lost.sort(key=lambda z: z[0] + 0.25 * z[1][7])
    out = [f"MONEY {part} rows {len(rows)} own {plain} last {digest}", str(sorted(c.items(), key=str))]
    pytest.fail("\n".join(out + [str(z) for z in lost[:5] + lost[-2:]]), pytrace=False)

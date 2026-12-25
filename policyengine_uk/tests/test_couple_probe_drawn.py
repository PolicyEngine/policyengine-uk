"""Made-up families only: fails on purpose to print its table. Not for merging."""
import random
from collections import Counter

import numpy as np
import pytest

from policyengine_uk.tests.couple_probe_lib import simulate

C, W = "child_tax_credit_reported", "working_tax_credit_reported"
SCHOOL = "UPPER_SECONDARY"
PER_YEAR = 40
VERSIONS = ("main", "before", "now", "alt", "alt2")


def draw(rng):
    """One family: a list of (role, values) and whether it is married."""
    elder = rng.randint(17, 72)
    couple = rng.random() < 0.65
    people = [("elder", {"age": elder})]
    if couple:
        kind = rng.choice(["narrow", "mid", "wide", "wide"])
        gap = {"narrow": rng.randint(0, 15), "mid": rng.randint(16, 19)}.get(kind, rng.randint(20, 35))
        partner = max(16, elder - gap)
        people.append(("partner", {"age": partner}))
        if partner < 20 and rng.random() < 0.3:
            people[-1][1]["current_education"] = SCHOOL
    for _ in range(rng.choice([0, 1, 1, 2, 3])):
        people.append(("child", {"age": rng.randint(0, 15)}))
    if elder >= 33 and rng.random() < 0.35:
        people.append(("young", {"age": rng.randint(16, 19), "current_education": SCHOOL}))
    if elder >= 40 and rng.random() < 0.15:
        people.append(("grown", {"age": rng.randint(20, elder - 17)}))
    if len(people) > 1 + couple and rng.random() < 0.5:
        for role, v in people:
            if role in ("elder", "partner"):
                v["is_parent"] = True
    share = {"elder": 0.45, "partner": 0.5, "young": 0.3, "grown": 0.3, "child": 0.03}
    for role, v in people:
        for name in (C, W):
            if rng.random() < share[role]:
                v[name] = rng.choice([500, 3000, 6000]) if rng.random() > 0.04 else -1000
        if role != "child":
            v["weekly_hours"] = rng.choice([0, 16, 24, 30, 40])
        if role in ("elder", "partner"):
            v["employment_income"] = rng.choice([0, 0, 0, 6000, 18000])
        if role == "child":
            v["childcare_expenses"] = rng.choice([0, 0, 3000])
        if rng.random() < 0.1:
            v["is_disabled_for_benefits"] = True
    return people, couple, couple and rng.random() < 0.7


def situation(families, kind, year, reverse=False):
    people, benunits, households = {}, {}, {}
    for i, (members, couple, married) in enumerate(families):
        names = []
        for j, (role, values) in enumerate(members):
            name = f"f{i}m{j}"
            names.append(name)
            people[name] = {k: {year: v} for k, v in values.items()}
            if kind == "roles":
                people[name]["is_claimant_or_partner"] = {year: role in ("elder", "partner")}
        entry = {
            "is_married": {"is_married": couple},
            "is_couple": {"is_couple": couple},
            "relation_type": {"relation_type": "COUPLE" if couple else "SINGLE"},
            "survey": {"is_married": married},
        }.get(kind, {})
        order = names[::-1] if reverse else names
        benunits[f"b{i}"] = {"members": order, "would_claim_uc": {year: False}, **{k: {year: v} for k, v in entry.items()}}
        households[f"h{i}"] = {"members": order}
    if reverse:
        people = dict(reversed(people.items()))
    return {"people": people, "benunits": benunits, "households": households}


def result(families, kind, year, version, reverse=False):
    s = simulate(situation(families, kind, year, reverse), version)
    out = {k: np.asarray(s.calculate(k, year), dtype=float) for k in ("child_tax_credit", "working_tax_credit", "tax_free_childcare_eligible_without_universal_credit")}
    return out["child_tax_credit"] + out["working_tax_credit"], out["tax_free_childcare_eligible_without_universal_credit"]


def describe(family):
    members, couple, married = family
    return " ".join(
        f"{role[0]}{v['age']}{'P' if v.get('is_parent') else ''}{'s' if 'current_education' in v else ''}"
        + (f"C{v[C]}" if C in v else "") + (f"W{v[W]}" if W in v else "") + (f"h{v['weekly_hours']}" if v.get("weekly_hours") else "")
        for role, v in members
    ) + (" married" if married else "")


def cause(family):
    """What in the family could make the fix move it against main."""
    members, couple, _ = family
    tags = []
    if any(v.get(x, 0) < 0 for _, v in members for x in (C, W)):
        tags.append("negative")
    if any(v.get(x, 0) > 0 for r, v in members for x in (C, W) if r in ("young", "grown")):
        tags.append("own16+")
    if any(v.get(x, 0) > 0 for r, v in members for x in (C, W) if r == "child"):
        tags.append("child<16")
    lost = [
        x for x in (C, W)
        if any(v.get(x, 0) > 0 for r, v in members if r == "partner")
        and not any(v.get(x, 0) > 0 for r, v in members if r == "elder")
    ]
    if lost:
        partner, elder = members[1][1], members[0][1]
        gap = elder["age"] - partner["age"]
        band = "<18" if partner["age"] < 18 else "18-19school" if partner["age"] < 20 and "current_education" in partner else "18-19" if partner["age"] < 20 else "20+"
        tags.append(f"onlypartner[{band},{'gap20+' if gap >= 20 else 'gap16-19' if gap >= 16 else 'gap<16'}{',flag' if 'is_parent' in partner else ''}]")
    return "+".join(tags) or "none"


@pytest.mark.parametrize("kind", ["none", "is_married", "is_couple", "relation_type", "survey"])
def test_drawn(kind):
    rng = random.Random(f"3556-{kind}")
    n = order = 0
    moved, further, closer, against, examples = Counter(), Counter(), Counter(), Counter(), {}
    tfc = Counter()
    for year in range(2015, 2025):
        families = [draw(rng) for _ in range(PER_YEAR)]
        n += len(families)
        law, _ = result(families, "roles", year, "now")
        r = {v: result(families, kind, year, v) for v in VERSIONS}
        reverse, _ = result(families, kind, year, "now", True)
        order += int((abs(reverse - r["now"][0]) > 0.5).sum())
        main = r["main"][0]
        for v in VERSIONS[1:]:
            now = r[v][0]
            tfc[v] += int((r[v][1] != r["main"][1]).sum())
            for i, family in enumerate(families):
                a, b = abs(main[i] - law[i]), abs(now[i] - law[i])
                if abs(now[i] - main[i]) > 0.5:
                    moved[v] += 1
                    if v == "now":
                        against[("up " if now[i] > main[i] else "down ") + ("FURTHER " if b > a + 0.5 else "") + cause(family)] += 1
                if b > a + 0.5:
                    further[v] += 1
                    if v == "now":
                        key = cause(family)
                        if key not in examples and len(examples) < 5:
                            examples[key] = f"{year} {describe(family)}: main {main[i]:.0f} before {r['before'][0][i]:.0f} now {now[i]:.0f} alt {r['alt'][0][i]:.0f} alt2 {r['alt2'][0][i]:.0f} law {law[i]:.0f}"
                elif a > b + 0.5:
                    closer[v] += 1
        moved["now v before"] += int((abs(r["now"][0] - r["before"][0]) > 0.5).sum())
        further["main off law"] += int((abs(main - law) > 0.5).sum())
        further["now off law"] += int((abs(r["now"][0] - law) > 0.5).sum())
        further["alt2 off law"] += int((abs(r["alt2"][0] - law) > 0.5).sum())
    lines = [f"== {kind}: {n} families, order differs {order}, moved {dict(moved)}", f"further from law than main {dict(further)}; closer {dict(closer)}; tfc moved {dict(tfc)}"]
    items = [f"{k}={c}" for k, c in sorted(against.items(), key=lambda x: -x[1])]
    lines += ["; ".join(items[i:i + 4]) for i in range(0, min(len(items), 32), 4)] + [f"ex {e}" for e in examples.values()]
    pytest.fail("\n" + "\n".join(lines), pytrace=False)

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


KEEP = ("receives_tax_credits_in_own_right", "is_child_or_qualifying_young_person_for_child_tax_credit", "would_claim_CTC", "would_claim_WTC")


def run(families, kind, year, version, reverse=False):
    s = simulate(situation(families, kind, year, reverse), version)
    total = sum(np.asarray(s.calculate(k, year), dtype=float) for k in ("child_tax_credit", "working_tax_credit"))
    return total, {k: np.asarray(s.calculate(k, year)) for k in KEEP if version != "main" or k != KEEP[0]}


def who(role, v, elder):
    if role != "partner":
        return role
    band = "16-17" if v["age"] < 18 else "18-19" if v["age"] < 20 else "20+"
    gap = elder["age"] - v["age"]
    return f"partner{band}/{'g20+' if gap >= 20 else 'g16-19' if gap >= 16 else 'g<16'}{'P' if v.get('is_parent') else ''}"


def mechanism(family, i, start, main, now):
    """What moved between two versions, from the variables themselves."""
    members, _, _ = family
    elder, tags, wrong = members[0][1], set(), False
    for x, name in ((C, "would_claim_CTC"), (W, "would_claim_WTC")):
        a, b = main[name][i], now[name][i]
        if a == b:
            continue
        by = {who(r, v, elder) for r, v in members if v.get(x, 0) > 0}
        own = {b_ for b_ in by if b_ == "elder" or b_.startswith("partner")}
        if a:
            wrong |= bool(own)
            tags.add("claim ended, reported by " + ",".join(sorted(own or by)))
        else:
            tags.add("claim restored, a negative entry no longer cancels it")
    child = KEEP[1]
    for j, (r, v) in enumerate(members):
        if main[child][start + j] != now[child][start + j]:
            tags.add(f"{who(r, v, elder)} with own award no longer a child")
    return ("WRONG " if wrong else "") + (" & ".join(sorted(tags)) or "UNEXPLAINED")


@pytest.mark.parametrize("kind", ["none", "is_married", "is_couple", "relation_type", "survey"])
def test_drawn(kind):
    rng = random.Random(f"second-{kind}")
    n, order, tables, ex = 0, [], {"before": Counter(), "now": Counter(), "alt": Counter()}, {}
    far = Counter()
    for year in range(2015, 2025):
        families = [draw(rng) for _ in range(PER_YEAR)]
        n += len(families)
        starts = np.cumsum([0] + [len(f[0]) for f in families])
        law, _ = run(families, "roles", year, "now")
        r = {v: run(families, kind, year, v) for v in ("main", "before", "now", "alt")}
        reverse, _ = run(families, kind, year, "now", True)
        main = r["main"][0]
        for i, family in enumerate(families):
            if abs(reverse[i] - r["now"][0][i]) > 0.5:
                order.append(f"{year} {describe(family)}: {r['now'][0][i]:.0f} reversed {reverse[i]:.0f}")
            for v in tables:
                x = r[v][0][i]
                if abs(x - main[i]) > 0.5:
                    m = mechanism(family, i, starts[i], r["main"][1], r[v][1])
                    tables[v][("up: " if x > main[i] else "down: ") + m] += 1
                    if abs(x - law[i]) > abs(main[i] - law[i]) + 0.5:
                        far[v + (" wrong" if "WRONG" in m else " other")] += 1
                        if v == "now" and "WRONG" not in m and len(ex) < 2:
                            ex[m] = f"{year} {describe(family)}: main {main[i]:.0f} now {x:.0f} law {law[i]:.0f} [{m}]"
    lines = [f"== {kind}: {n} families; moved {({k: sum(t.values()) for k, t in tables.items()})}; WRONG {({k: sum(c for m, c in t.items() if 'WRONG' in m) for k, t in tables.items()})}; further from law {dict(far)}"]
    items = [f"{k} ={c}" for k, c in sorted(tables["now"].items(), key=lambda x: -x[1])]
    lines += ["; ".join(items[i:i + 3]) for i in range(0, min(len(items), 30), 3)]
    lines += [f"alt: {k} ={c}" for k, c in tables["alt"].items() if "WRONG" in k][:2]
    lines += [f"ex {e}" for e in ex.values()] + [f"order {o}" for o in order[:2]]
    pytest.fail("\n" + "\n".join(lines), pytrace=False)

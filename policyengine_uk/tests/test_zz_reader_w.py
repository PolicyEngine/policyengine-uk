"""Throwaway table for a review: not for merging."""
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

F, W, A = "is_foster_parent", "foster_parent_work_agreed_for_free_hours", "foster_child_work_agreed_for_free_hours"
KNOWN = set(CountryTaxBenefitSystem().variables)
V = "extended_childcare_entitlement_per_child"
YEARS = [2019, 2021, 2023, 2024, 2025, 2026, 2028, 2031]


def adult(rng, foster):
    kind = rng.choice(["job", "job", "fosters", "volunteer", "ended", "none"] if foster else ["job", "job", "job", "ended", "none"])
    pay = float(rng.choice([1000, 30000, 30000, 60000]))
    a = dict(age=35, is_parent=True, employment_income=0.0, self_employment_income=0.0, hours_worked=0.0, **{F: foster, W: True})
    if kind == "job":
        a["employment_income"] = pay
    elif kind == "fosters":
        a.update(self_employment_income=float(rng.choice([1000, 25000, 25000])), **{W: False})
    elif kind == "volunteer":
        a.update(hours_worked=200.0, **{W: False})
    elif kind == "ended":
        a.update(employment_income=pay, **{W: False})
    return kind, a


def works(kind, a, foster_child, year):
    """Regs 14(3), 15(3), 16 and 17: fostering is self-employment, but not for the foster child."""
    if kind in ("none", "volunteer", "ended"):
        return False
    if kind == "fosters" and foster_child:
        return False
    waived = a[F] and (foster_child or year >= 2023)
    return waived or a["employment_income"] + a["self_employment_income"] >= 11000


def build(year, homes):
    people, bens, hhs = {}, {}, {}
    for h, (ads, kids) in enumerate(homes):
        n = []
        for i, p in enumerate([a for _, a in ads] + kids):
            people[f"p{h}_{i}"] = {k: {year: v} for k, v in p.items() if k in KNOWN}
            n.append(f"p{h}_{i}")
        bens[f"b{h}"], hhs[f"h{h}"] = {"members": n}, {"members": n, "region": {year: "LONDON"}}
    return Simulation(situation={"people": people, "benunits": bens, "households": hhs})


def one(year):
    rng = random.Random(3611 + year)
    homes = []
    for _ in range(60):
        n = rng.choice([1, 2, 2, 2])
        ads = [adult(rng, i == 0 or rng.random() < 0.5) for i in range(n)]
        kid = lambda foster: dict(age=0, is_looked_after_by_local_authority=foster, **{A: foster})
        kids = [kid(True), kid(False)]
        for k in kids:
            back = rng.choice([3, 3, 1] if year >= 2025 else [3])
            k["date_of_birth"] = (year - back) * 10000 + (115 if back == 3 else 601)
            k["age"] = back
        homes.append((ads, kids))
    got = np.asarray(build(year, homes).calculate(V, year))
    full = build(year, [([("job", dict(adult(rng, False)[1], employment_income=30000.0, self_employment_income=0.0, hours_worked=0.0, **{W: True}))], [k]) for _, ks in homes for k in ks[1:]] )
    rate = {}
    r = np.asarray(full.calculate(V, year))
    for (_, ks), x in zip(homes, r[1::2]):
        rate[ks[1]["age"]] = round(float(x), 2)
    lines, i, rows = [], 0, {}
    for ads, kids in homes:
        i += len(ads)
        for k in kids:
            foster = k["is_looked_after_by_local_authority"]
            if k["age"] in rate:
                due = rate[k["age"]] if all(works(t, a, foster, year) for t, a in ads) else 0
                g = round(float(got[i]), 2)
                if abs(g - due) > 0.02:
                    key = f"{'foster' if foster else 'own'} age{k['age']} " + "+".join(t + ("(f)" if a[F] else "") + f" {a['employment_income'] + a['self_employment_income']:.0f}" for t, a in ads)
                    rows[f"{key}: got {g} due {due}"] = rows.get(f"{key}: got {g} due {due}", 0) + 1
            i += 1
    out = [f"Y{year} children {2 * len(homes)} off the law {sum(rows.values())} rates {rate}"]
    return out + [f"Y{year} {k} x{n}" for k, n in sorted(rows.items())]


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_kinds(part):
    pytest.fail("\n".join(x[:300] for y in YEARS[part::4] for x in one(y)), pytrace=False)

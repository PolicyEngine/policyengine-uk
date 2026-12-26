"""Throwaway table for a review: not for merging."""
import random
import sys
from pathlib import Path

import numpy as np
import pytest

from policyengine_uk import Simulation

sys.path.insert(0, str(Path(__file__).parent))
import zz_draw_e as z

DFE = "gov.dfe.extended_childcare_entitlement."
V = ["universal_childcare_entitlement", "targeted_childcare_entitlement",
     "extended_childcare_entitlement_per_child", "extended_childcare_entitlement_total_per_child"]


def kid(year, age, foster=False, **more):
    k = dict(age=age, date_of_birth=(year - age) * 10000 + 115)
    if foster:
        k.update(is_looked_after_by_local_authority=True, foster_child_work_agreed_for_free_hours=True)
    return {**k, **more}


def adult(pay, foster=True, **more):
    return dict(age=35, employment_income=pay, is_parent=True, is_foster_parent=foster, **more)


def run(year, members, reform=None, claims=None):
    names = [f"p{i}" for i in range(len(members))]
    s = Simulation(situation={
        "people": {n: {k: {year: v} for k, v in m.items()} for n, m in zip(names, members)},
        "benunits": {"b": {"members": names, **{k: {year: v} for k, v in (claims or {}).items()}}},
        "households": {"h": {"members": names, "region": {year: "LONDON"}}}},
        **({"reform": {DFE + reform: {f"{year}-01-01.2100-12-31": False}}} if reform else {}))
    return [[round(float(x), 2) for x in s.calculate(v, year)] for v in V]


def test_probe():
    o = []
    y = 2026
    two = [adult(1000), kid(y, 3), kid(y, 3, True)]
    o.append(f"P base {run(y, two)}")
    o.append(f"P waiver off {run(y, two, 'foster_minimum_income_waived')}")
    o.append(f"P foster off {run(y, two, 'foster_children_eligible')}")
    o.append(f"P foster off 2yo 60k {run(y, [adult(60000), kid(y, 2, True)], 'foster_children_eligible')}")
    o.append(f"P joint one unmarked {run(y, [adult(30000), adult(1000, False), kid(y, 3, True)])}")
    for c in ("would_claim_universal_childcare", "would_claim_targeted_childcare", "would_claim_extended_childcare"):
        o.append(f"P {c}=F {run(y, [adult(60000), kid(y, 3, True), kid(y, 2, True), kid(y, 2)], claims={c: False})}")
    for yr in (2018, 2022, 2024, 2026):
        for age, pay in ((3, 1000), (3, 30000), (2, 30000)):
            a = run(yr, [adult(pay), kid(yr, age, True)])
            b = run(yr, [adult(pay, early_years_term_share_before_school=1.0),
                         kid(yr, age, True, early_years_term_share_before_school=1.0)])
            o.append(f"P legacy {yr} age{age} pay{pay} native {[q[1] for q in a]} legacy {[q[1] for q in b]}")
    o.append(f"P older foster 10 {run(y, [adult(1000), kid(y, 3), kid(y, 10, True)])}")
    o.append(f"P cap 20h {run(y, [adult(1000), kid(y, 3, True, max_free_entitlement_hours_used=20.0), kid(y,1,True)])}")
    pytest.fail("\n".join(o))


@pytest.mark.parametrize("year", [2016, 2018, 2021, 2023, 2024, 2025, 2026])
def test_base_hours(year):
    rng = random.Random(77 + year)
    homes = [(rng.choice(z.REGIONS), [z.draw(rng, year) for _ in range(rng.choice([1, 1, 2]))]) for _ in range(330)]
    s = z.build(year, homes, True)
    old = z.build(year, homes, False)
    t, u = (np.asarray(s.calculate(v, year)) for v in V[:2][::-1])
    t0 = np.asarray(old.calculate(V[1], year))
    tg = np.asarray(s.calculate("targeted_childcare_entitlement_eligible", year))
    scale = s.tax_benefit_system.parameters(f"{year}-04-30").gov.dfe.childcare_funding_rate
    r = {a: float(scale.calc(np.array([float(a)]))[0]) for a in (2, 3)}
    i = b = n = bad = own = 0
    o = []
    for region, fams in homes:
        eng = region not in z.REGIONS[4:]
        for adults, kids in fams:
            i += len(adults)
            for k in kids:
                n += 1
                born = k["date_of_birth"]
                school = (born // 10000 + 4 + (born % 10000 >= 901)) * 10000 + 901
                wt = wu = 0
                for st in (year * 10000 + 401, year * 10000 + 901, (year + 1) * 10000 + 101):
                    if not eng or st >= school:
                        continue
                    if z.plus(born, 36) < st:
                        wu += 190 * r[3]
                    elif z.plus(born, 24) < st and (tg[b] or k["foster_child_work_agreed_for_free_hours"]):
                        wt += 190 * r[2]
                if abs(wt - t[i]) > .06 or abs(wu - u[i]) > .06:
                    bad += 1
                    if len(o) < 4:
                        o.append(f"B want {wt:.2f} {wu:.2f} got {t[i]:.2f} {u[i]:.2f} {k} tg {tg[b]}")
                own += (not k["foster_child_work_agreed_for_free_hours"]) and abs(t[i] - t0[i]) > .02
                i += 1
            b += 1
    pytest.fail("\n".join([f"T{year} children {n} wrong {bad} others moved {own}"] + o))

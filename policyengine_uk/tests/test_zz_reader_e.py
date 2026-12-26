"""Throwaway table for a review: not for merging."""
import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

NLW = {2015: 6.50, 2016: 7.20, 2017: 7.50, 2018: 7.83, 2019: 8.21, 2020: 8.72, 2021: 8.91,
       2022: 9.50, 2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}
NEW = ("is_foster_parent", "foster_child_work_agreed_for_free_hours")
REGIONS = ["LONDON", "NORTH_EAST", "SOUTH_EAST", "ENGLAND2", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
OUT = ["universal_childcare_entitlement", "targeted_childcare_entitlement",
       "extended_childcare_entitlement_per_child", "extended_childcare_entitlement_total_per_child"]
GROUP = ["tax_free_childcare", "universal_credit", "child_benefit", "pension_credit",
         "extended_childcare_entitlement"]
HH = ["household_net_income", "gov_spending"]


def draw(rng, year):
    low = round(16 * 52 * NLW[min(year, 2026)])
    adults = []
    for _ in range(rng.choice([1, 1, 2, 2, 2])):
        a = dict(age=rng.choice([25, 35, 35, 44]), is_parent=True,
                 employment_income=float(rng.choice([0, 0, 1, 1000, low - 2, low + 2, 30000, 30000, 60000,
                                                     99999, 100000, 100001, 150000])),
                 self_employment_income=float(rng.choice([0] * 8 + [-500, -20000, 900, 25000])),
                 tax_free_childcare_qualifying_temporary_absence=rng.random() < 0.15,
                 tax_free_childcare_on_carers_leave=rng.random() < 0.06,
                 tax_free_childcare_self_employment_start_up_period=False,
                 uc_limited_capability_for_WRA=rng.random() < 0.15,
                 receives_carers_allowance=rng.random() < 0.08,
                 is_foster_parent=rng.random() < 0.6)
        if a["self_employment_income"] and rng.random() < 0.3:
            a["tax_free_childcare_self_employment_start_up_period"] = True
        adults.append(a)
    kids = []
    for _ in range(rng.choice([1, 2, 2, 3])):
        kind = rng.choice(["own", "own", "agreed", "agreed", "unagreed"])
        age = rng.choice([0, 1, 2, 3, 3, 4, 4, 9, 17])
        born = (year - age) * 10000 + rng.choice([115, 331, 401, 520, 831, 901, 1005, 1007, 1130, 1231]) \
            - 0
        if born % 10000 > 1006:
            born -= 10000 if age and rng.random() < 0.5 else 0
        k = dict(age=year - born // 10000 - (born % 10000 > 1006), date_of_birth=born,
                 is_looked_after_by_local_authority=kind != "own",
                 foster_child_work_agreed_for_free_hours=kind == "agreed",
                 is_child_parental_leave_is_for=kind == "own" and rng.random() < 0.3,
                 childcare_expenses=float(rng.choice([0, 4000])))
        if k["age"] < 0:
            k["age"] = 0
        kids.append(k)
    return adults, kids


def build(year, homes, inputs, limit=None):
    people, bens, hhs, idx = {}, {}, {}, []
    known = None
    for h, (region, fams) in enumerate(homes):
        hm = []
        for f, (adults, kids) in enumerate(fams):
            m = []
            for i, p in enumerate(adults + kids):
                n = f"p{h}_{f}_{i}"
                m.append(n)
                people[n] = {k: {year: v} for k, v in p.items() if inputs or k not in NEW}
            bens[f"b{h}_{f}"] = {"members": m}
            hm += m
        hhs[f"h{h}"] = {"members": hm, "region": {year: "NORTH_WEST" if region == "ENGLAND2" else region}}
    kw = {}
    if limit:
        kw["reform"] = {"gov.dfe.extended_childcare_entitlement.income.limit": {f"{year}-01-01.2100-12-31": limit}}
    return Simulation(situation={"people": people, "benunits": bens, "households": hhs}, **kw)


def plus(born, months):
    y, m, d = born // 10000, born // 100 % 100, born % 100
    m += months
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return y * 10000 + m * 100 + d


def hours(year, t, born, start):
    """Weekly hours in total for a working family, from the commencement dates."""
    if plus(born, 36) < start:
        return 30 if start >= 20170901 else 0
    if plus(born, 24) < start:
        return 30 if start >= 20250901 else 15 if start >= 20240401 else 0
    if plus(born, 9) < start:
        return 30 if start >= 20250901 else 15 if start >= 20240901 else 0
    return 0


def oracle(year, england, adults, kids, unable, ani, base_targeted, rates, limit):
    low = 16 * 52 * NLW.get(year, NLW[2026])
    placed = any(k["foster_child_work_agreed_for_free_hours"] and k["age"] < 18 for k in kids)
    result = []
    for k in kids:
        looked, agreed = k["is_looked_after_by_local_authority"], k["foster_child_work_agreed_for_free_hours"]
        born, value = k["date_of_birth"], 0
        school = (born // 10000 + 4 + (born % 10000 >= 901)) * 10000 + 901
        for t, start in enumerate((year * 10000 + 401, year * 10000 + 901, (year + 1) * 10000 + 101)):
            if not england or start >= school:
                continue
            w = hours(year, t, born, start)
            fosters = [a["is_foster_parent"] and placed for a in adults]
            if looked:
                if not (agreed and any(fosters)) or start < 20180831:
                    continue
            waiver_on = (start >= 20230330) or (looked and start < 20221201)

            def three(i):
                a = adults[i]
                f = fosters[i] and waiver_on
                pay, se = a["employment_income"], a["self_employment_income"]
                parental = a["tax_free_childcare_qualifying_temporary_absence"]
                carers = a["tax_free_childcare_on_carers_leave"] and year >= 2024
                startup = a["tax_free_childcare_self_employment_start_up_period"]
                works = pay > 0 or se != 0 or parental or carers or startup
                waived = f or carers or startup or (parental and not k["is_child_parental_leave_is_for"])
                return works and (waived or pay + se >= low) and ani[i] <= limit

            def ok(i):
                if three(i):
                    return True
                if not unable[i] or len(adults) == 1 or not three(1 - i):
                    return False
                if year <= 2022:
                    return ani[i] <= limit and not adults[1 - i]["receives_carers_allowance"]
                return True

            if not all(ok(i) for i in range(len(adults))):
                continue
            age = 3 if plus(born, 36) < start else 2 if plus(born, 24) < start else 1
            base = 15 if age == 3 else 15 if age == 2 and (base_targeted or (looked and agreed)) else 0
            value += rates[t][age] * 190 * max(w - base, 0)
        result.append(round(value, 2))
    return result


def digest(x):
    return hashlib.sha256(np.round(np.asarray(x, float), 2).tobytes()).hexdigest()[:8]


@pytest.mark.parametrize("year", list(range(2015, 2029)) + [-2021, -2026])
def test_table(year):
    limit = 100000
    if year < 0:
        year, limit = -year, 60000
    rng = random.Random(9100 + year + limit)
    homes = []
    for _ in range(330):
        fams = [draw(rng, year) for _ in range(rng.choice([1, 1, 1, 2]))]
        homes.append((rng.choice(REGIONS), fams))
    reform = None if limit == 100000 else limit
    without = build(year, homes, False, reform)
    lines = [f"Y{year} L{limit} plain " + " ".join(
        f"{v[:14]}={np.asarray(without.calculate(v, year)).sum():.2f}:{digest(without.calculate(v, year))}"
        for v in OUT + GROUP + HH)]
    if NEW[0] not in without.tax_benefit_system.variables:
        pytest.fail("\n".join(lines))
    sim = build(year, homes, True, reform)
    calc = {v: np.asarray(sim.calculate(v, year)) for v in OUT + GROUP + HH}
    old = {v: np.asarray(without.calculate(v, year)) for v in OUT + GROUP + HH}
    lines.append(f"Y{year} input: " + " ".join(
        f"{v[:14]}:+{int((calc[v] > old[v] + .02).sum())}/-{int((calc[v] < old[v] - .02).sum())}" for v in calc))
    ani = np.asarray(sim.calculate("adjusted_net_income", year))
    unable = np.asarray(sim.calculate("extended_childcare_entitlement_limited_capability_or_specified_benefit", year))
    both = np.asarray(sim.calculate("is_claimant_or_partner", year))
    tgt = np.asarray(sim.calculate("targeted_childcare_entitlement_eligible", year))
    scale = sim.tax_benefit_system.parameters(f"{year}-04-30").gov.dfe.childcare_funding_rate
    rates = [{1: float(scale.calc(np.array([1.]))[0]), 2: float(scale.calc(np.array([2.]))[0]),
              3: float(scale.calc(np.array([3.]))[0])}] * 3
    lines.append(f"Y{year} rates {rates[0]}")
    i = b = 0
    count = wrong = worse = 0
    shown = 0
    for region, fams in homes:
        england = region not in REGIONS[4:]
        for adults, kids in fams:
            na, nk = len(adults), len(kids)
            if not (both[i:i + na].all() and not both[i + na:i + na + nk].any()):
                lines.append("ROLE")
            want = oracle(year, england, adults, kids, unable[i:i + na], ani[i:i + na], tgt[b], rates, limit)
            got = calc[OUT[2]][i + na:i + na + nk]
            was = old[OUT[2]][i + na:i + na + nk]
            for k, w, g, o in zip(kids, want, got, was):
                count += 1
                if abs(w - g) > 0.06:
                    wrong += 1
                    if abs(o - w) < abs(g - w) - .05:
                        worse += 1
                    if shown < 4:
                        shown += 1
                        sa = [{x[:22]: v for x, v in a.items() if v and x not in ("age", "is_parent")} for a in adults]
                        lines.append(f"W want {w} got {g:.2f} main {o:.2f} kid { {x[:12]: v for x, v in k.items() if v} } placed {sum(q['foster_child_work_agreed_for_free_hours'] for q in kids)} adults {sa} ani {ani[i:i+na]} un {unable[i:i+na]} tg {tgt[b]}")
            i += na + nk
            b += 1
    lines.append(f"Y{year} L{limit} children {count} wrong {wrong} worse {worse} paid {(calc[OUT[2]] > 0).sum()}")
    pytest.fail("\n".join(lines))

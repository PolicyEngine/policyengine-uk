"""Throwaway table for a review: not for merging."""
import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

NLW = {2015: 6.50, 2016: 7.20, 2017: 7.50, 2018: 7.83, 2019: 8.21, 2020: 8.72, 2021: 8.91,
       2022: 9.50, 2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}
WORK = "foster_parent_work_agreed_for_free_hours"
AGREED = "foster_child_work_agreed_for_free_hours"
NEW = ("is_foster_parent", AGREED, WORK)
REGIONS = ["LONDON", "NORTH_EAST", "SOUTH_EAST", "NORTH_WEST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
EXT = "extended_childcare_entitlement_per_child"
REST = ["universal_childcare_entitlement", "targeted_childcare_entitlement",
        "extended_childcare_entitlement_total_per_child"]
GROUP = ["tax_free_childcare", "universal_credit", "child_benefit", "pension_credit"]


def draw(rng, year, work):
    pay = [0, 0, 0, 1, 1000, 30000, 30000, 60000, 99999, 100000, 100000.01, 100100, 100200, 150000]
    if year <= 2026:
        low = round(16 * 52 * NLW[year])
        pay += [low - 2, low + 2]
    adults = []
    for _ in range(rng.choice([1, 2, 2, 2])):
        e = float(rng.choice(pay))
        s = float(rng.choice([0] * 8 + [-500, -20000, 900, 25000])) if e <= 60000 else 0.0
        a = dict(age=rng.choice([25, 35, 35, 44, 68]), is_parent=True, employment_income=e, self_employment_income=s,
                 tax_free_childcare_qualifying_temporary_absence=rng.random() < 0.1,
                 tax_free_childcare_on_carers_leave=rng.random() < 0.05,
                 tax_free_childcare_self_employment_start_up_period=s != 0 and rng.random() < 0.3,
                 uc_limited_capability_for_WRA=rng.random() < (0.45 if e == 0 else 0.1),
                 receives_carers_allowance=rng.random() < 0.08,
                 is_foster_parent=rng.random() < 0.6)
        if work and rng.random() < 0.25:
            a[WORK] = False
        adults.append(a)
    kids = []
    for _ in range(rng.choice([1, 2, 2, 3])):
        kind = rng.choice(["own", "own", "agreed", "agreed", "agreed", "unagreed"])
        age = rng.choice([0, 1, 1, 2, 2, 3, 3, 3, 4, 9])
        born = (year - age) * 10000 + rng.choice([115, 331, 401, 520, 831, 901, 1005, 1007, 1130, 1231])
        if born % 10000 > 1006 and (not age or rng.random() < 0.5):
            born -= 10000
        kids.append(dict(age=year - born // 10000 - (born % 10000 > 1006), date_of_birth=born,
                         is_looked_after_by_local_authority=kind != "own", **{AGREED: kind == "agreed"},
                         is_child_parental_leave_is_for=kind == "own" and rng.random() < 0.3,
                         childcare_expenses=float(rng.choice([0, 4000]))))
    return adults, kids


def build(year, homes, known=None, inputs=True):
    people, bens, hhs = {}, {}, {}
    for h, (region, fams) in enumerate(homes):
        hm = []
        for f, (adults, kids) in enumerate(fams):
            m = []
            for i, p in enumerate(adults + kids):
                n = f"p{h}_{f}_{i}"
                m.append(n)
                people[n] = {k: {year: v} for k, v in p.items() if k not in NEW or (inputs and k in known)}
            bens[f"b{h}_{f}"] = {"members": m}
            hm += m
        hhs[f"h{h}"] = {"members": hm, "region": {year: region}}
    return Simulation(situation={"people": people, "benunits": bens, "households": hhs})


def known_inputs():
    from policyengine_uk import CountryTaxBenefitSystem
    v = CountryTaxBenefitSystem().variables
    return {n for n in NEW if n in v}


KNOWN = known_inputs()


def plus(born, months):
    y, m, d = born // 10000, born // 100 % 100, born % 100
    m += months
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return y * 10000 + m * 100 + d


def weekly(born, start):
    if plus(born, 36) < start:
        return 30 if start >= 20170901 else 0
    if plus(born, 24) < start:
        return 30 if start >= 20250901 else 15 if start >= 20240401 else 0
    if plus(born, 9) < start:
        return 30 if start >= 20250901 else 15 if start >= 20240901 else 0
    return 0


def oracle(year, england, adults, kids, unable, targeted, rates):
    """Regulations read term by term: SI 2016/1257, SI 2022/1134 as made and as amended by SI 2023/276."""
    low = 16 * 52 * NLW.get(year, 14)
    placed = any(k[AGREED] and k["age"] < 18 for k in kids)
    out = []
    for k in kids:
        looked, agreed, born, value = k["is_looked_after_by_local_authority"], k[AGREED], k["date_of_birth"], 0
        school = (born // 10000 + 4 + (born % 10000 >= 901)) * 10000 + 901
        for start in (year * 10000 + 401, year * 10000 + 901, (year + 1) * 10000 + 101):
            fosters = [a["is_foster_parent"] and placed for a in adults]
            if not england or start >= school or (looked and (not agreed or not any(fosters) or start < 20180831)):
                continue
            waiver = start >= 20230330 or (looked and start < 20221201)

            def works(i):
                a = adults[i]
                pay, se = a["employment_income"], a["self_employment_income"]
                parental = a["tax_free_childcare_qualifying_temporary_absence"]
                carers = a["tax_free_childcare_on_carers_leave"] and year >= 2024
                startup = a["tax_free_childcare_self_employment_start_up_period"]
                job = (pay > 0 or se != 0 or parental or carers or startup) and a.get(WORK, True)
                free = (fosters[i] and waiver) or carers or startup or (parental and not k["is_child_parental_leave_is_for"])
                return job and (free or pay + se >= low) and pay + max(se, 0) <= 100000

            def ok(i):
                if works(i):
                    return True
                if not unable[i] or len(adults) == 1 or not works(1 - i):
                    return False
                if start < 20221201:
                    a = adults[i]
                    return (a["employment_income"] + max(a["self_employment_income"], 0) <= 100000
                            and not adults[1 - i]["receives_carers_allowance"])
                # reg 15 as made: only the parent (here the foster parent) could rely on limited capability
                return start >= 20230330 or not looked or fosters[i]

            if all(ok(i) for i in range(len(adults))):
                age = 3 if plus(born, 36) < start else 2 if plus(born, 24) < start else 1
                base = 15 if age == 3 or (age == 2 and (targeted or (looked and agreed))) else 0
                value += rates[age] * 38 / 3 * max(weekly(born, start) - base, 0)
        out.append(round(value, 2))
    return out


def dig(x):
    return hashlib.sha256(np.round(np.asarray(x, float), 1).tobytes()).hexdigest()[:4]


YEARS = [2015] + list(range(2018, 2032))


@pytest.mark.parametrize("work", [False, True])
@pytest.mark.parametrize("part", [0, 1, 2])
def test_table(part, work):
    lines, wrong = [], []
    for year in YEARS[part::3]:
        a, b = one(year, work)
        lines += a
        wrong += b
    pytest.fail("\n".join(lines + wrong[:5]), pytrace=False)


def one(year, work):
    rng = random.Random(77000 + year + 50 * work)
    homes = [(rng.choice(REGIONS), [draw(rng, year, work) for _ in range(rng.choice([1, 1, 1, 2]))]) for _ in range(45)]
    sim = build(year, homes, KNOWN)
    calc = {v: np.asarray(sim.calculate(v, year)) for v in REST + GROUP + [EXT, "household_net_income", "gov_spending"]}
    unable = np.asarray(sim.calculate("extended_childcare_entitlement_limited_capability_or_specified_benefit", year))
    tgt = np.asarray(sim.calculate("targeted_childcare_entitlement_eligible", year))
    scale = sim.tax_benefit_system.parameters(f"{year}-04-30").gov.dfe.childcare_funding_rate
    rates = {a: float(scale.calc(np.array([float(a)]))[0]) for a in (1, 2, 3)}
    tag = f"Y{year}{'Q' if work else 'P'}"
    digests, wrong, bad = [], [], 0
    i = b = 0
    for h, (region, fams) in enumerate(homes):
        i0, b0 = i, b
        for adults, kids in fams:
            na, nk = len(adults), len(kids)
            want = oracle(year, region in REGIONS[:5], adults, kids, unable[i:i + na], tgt[b], rates)
            got = calc[EXT][i + na:i + na + nk]
            for w, g, k in zip(want, got, kids):
                if abs(w - g) > 0.06:
                    bad += 1
                    wrong.append(f"{tag} h{h} want {w} got {g:.2f} {'agreed' if k[AGREED] else 'unagr' if k['is_looked_after_by_local_authority'] else 'own'} {k['date_of_birth']} " + "|".join(
                        " ".join(f"{x[:3]+x[-9:]}={v}" for x, v in a.items() if v is not None and v != 0 and x not in ("age", "is_parent") or x == WORK) for a in adults) + f" un {unable[i:i+na].astype(int)} tg {int(tgt[b])}")
            i += na + nk
            b += 1
        digests.append(dig(calc[EXT][i0:i])[:3] + dig(np.concatenate([calc[v][i0:i] for v in REST]))[:3]
                       + dig(np.concatenate([calc[v][b0:b] for v in GROUP] + [[calc["household_net_income"][h], calc["gov_spending"][h]]]))[:2])
    lines = [f"{tag} D " + "".join(digests), f"{tag} children {len(calc[EXT])} paid {(calc[EXT] > 0).sum()} wrong {bad}"]
    return lines, [w[:395] for w in wrong[:3]]

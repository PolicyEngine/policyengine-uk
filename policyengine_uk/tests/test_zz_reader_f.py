"""Throwaway reader table. Not for merging."""

import hashlib
from fractions import Fraction as F

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

REGIONS = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = [
    "is_WTC_eligible", "WTC_worker_element", "working_tax_credit", "child_tax_credit",
    "housing_benefit", "council_tax_reduction", "council_tax_benefit", "universal_credit",
    "meets_universal_credit_criteria_for_targeted_childcare_entitlement",
    "targeted_childcare_entitlement", "extended_childcare_entitlement", "tax_free_childcare",
    "best_start_foods", "scottish_child_payment", "household_net_income",
    "hbai_household_net_income",
]


def build(year, homes, reform=None):
    people, benunits, households = {}, {}, {}
    d = lambda x: {k: {year: v} for k, v in x.items()}
    for n, (families, household) in enumerate(homes):
        everyone = []
        for m, (members, benunit) in enumerate(families):
            names = [f"p{n}_{m}_{i}" for i in range(len(members))]
            everyone += names
            for name, member in zip(names, members):
                people[name] = d(member)
            benunits[f"b{n}_{m}"] = {"members": names, **d(benunit)}
        households[f"h{n}"] = {"members": everyone, **d(household)}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


RAW = {
    "is_WTC_eligible": ("joint_weekly_hours", lambda b, h: b.sum(h)),
    "WTC_worker_element": ("joint_weekly_hours", lambda b, h: b.sum(h)),
    "meets_universal_credit_criteria_for_targeted_childcare_entitlement": (
        "whole_pence", lambda x: x),
}


def values(year, homes, reform=None, old=False):
    sim = build(year, homes, reform)
    saved = []
    if old:
        for v, (name, raw) in RAW.items():
            for f in sim.tax_benefit_system.variables[v].formulas.values():
                g = f.__globals__
                if name in g and g[name] is not raw:
                    saved.append((g, name, g[name]))
                    g[name] = raw
    try:
        return {v: np.asarray(sim.calculate(v, year, map_to="household"), dtype=float) for v in OUT}, sim
    finally:
        for g, name, was in reversed(saved):
            g[name] = was


def digest(r):
    h = hashlib.sha256()
    for v in OUT:
        h.update(np.round(r[v], 2).astype(np.float32).tobytes())
    return h.hexdigest()[:10]


def compare(year, homes, kinds, reform=None):
    new, sim = values(year, homes, reform)
    old, _ = values(year, homes, reform, old=True)
    lines = [f"{year} n={len(homes)} asis={digest(new)} old={digest(old)}"]
    moved = np.zeros(len(homes), bool)
    for v in OUT:
        moved |= np.abs(new[v] - old[v]) > 0.005
    dn = new["household_net_income"] - old["household_net_income"]
    tally = {}
    for i in np.flatnonzero(moved):
        k = (kinds[i], "lose" if dn[i] < -0.005 else "gain" if dn[i] > 0.005 else "level")
        t = tally.setdefault(k, [0, 0.0, i])
        t[0] += 1
        if abs(dn[i]) > abs(t[1]):
            t[1], t[2] = dn[i], i
    for (kind, way), (count, most, i) in sorted(tally.items()):
        parts = " ".join(
            f"{v[:14]}:{new[v][i] - old[v][i]:+.2f}" for v in OUT if abs(new[v][i] - old[v][i]) > 0.005)
        lines.append(f"  {kind} {way} {count} max {most:+.2f} #{i} {parts}")
    return lines, new, old, sim


def hours_pair(rng, kind):
    """Exact hours in 1/3600ths."""
    if kind.startswith("exact"):
        total = F(int(kind[5:]))
        den = int(rng.choice([4, 10, 100, 60, 3]))
        first = F(int(rng.integers(16 * den, int(total) * den + 1)), den)
        return first, total - first
    if kind.startswith("under"):
        total = F(int(kind[5:])) - F(1, 60)
        first = F(int(rng.integers(160, int(kind[5:]) * 10 - 1)), 10)
        return first, total - first
    if kind == "short":  # 24 together, nobody at 16
        first = F(int(rng.integers(121, 160)), 10)
        return first, 24 - first
    if kind == "zero":
        return F(0), F(int(rng.choice([0, 16, 24, 30])))
    if kind == "negative":
        return F(-5), F(int(rng.choice([24, 29, 30, 35])))
    return F(int(rng.integers(0, 500)), 10), F(int(rng.integers(0, 500)), 10)


KINDS = ["exact24", "exact30", "exact24", "exact30", "under24", "under30", "short", "zero", "negative", "random"]


def family17(rng, year, kind):
    a, b = hours_pair(rng, kind)
    couple = rng.random() < 0.85
    kids = int(rng.choice([0, 1, 2, 3], p=[0.15, 0.4, 0.3, 0.15]))
    disabled = rng.random() < 0.1
    income = [0.0, 0.0]
    if rng.random() < 0.8:
        income = [float(rng.integers(0, 1_400_000)) / 100, float(rng.integers(0, 900_000)) / 100]
    adults = []
    for i, h in enumerate([a, b][: 2 if couple else 1]):
        x = {"age": int(rng.integers(26, 59)), "employment_income": income[i],
             "is_disabled_for_benefits": bool(disabled and i == 0)}
        if year % 3 == 0:
            x["hours_worked"] = float(h * 52)
        else:
            x["weekly_hours"] = float(h)
        adults.append(x)
    if rng.random() < 0.1:
        adults[0]["self_employment_income"] = -3000.0
    claims = rng.random() < 0.9
    adults[0]["working_tax_credit_reported"] = 2000.0 if claims else 0.0
    adults[0]["child_tax_credit_reported"] = 2000.0 if kids else 0.0
    adults[0]["housing_benefit_reported"] = 1000.0
    children = [{"age": int(rng.choice([1, 2, 2, 3, 5, 9, 14]))} for _ in range(kids)]
    # the law, worked in exact fractions, for families without disability
    want = None
    if not disabled:
        hs = [a, b] if couple else [a]
        if kids and couple:
            ok = max(hs) >= 16 and sum(hs) >= 24
            thirty = ok and (max(hs) >= 30 or sum(hs) >= 30)
        elif kids:
            ok = a >= 16
            thirty = a >= 30
        else:
            ok = thirty = max(hs) >= 30
        want = (ok and claims, thirty and claims)
    return adults + children, want


NO_UC = {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": False, "would_claim_pc": False}


def test_f17():
    lines = []
    for year in (2018, 2024):
        rng = np.random.default_rng(3317 + year)
        homes, kinds, wants = [], [], []
        for n in range(500):
            kind = KINDS[n % len(KINDS)]
            members, want = family17(rng, year, kind)
            families = [(members, NO_UC)]
            if rng.random() < 0.2:
                other, w2 = family17(rng, year, str(rng.choice(KINDS)))
                families.append((other, NO_UC))
                want = None if want is None or w2 is None else tuple(int(x) + int(y) for x, y in zip(want, w2))
            region = REGIONS[int(rng.integers(5))]
            homes.append((families, {"region": region, "rent": float(rng.choice([0, 6000, 9000])),
                                     "tenure_type": "RENT_PRIVATELY"}))
            kinds.append(kind + ("+2nd" if len(families) > 1 else ""))
            wants.append(want)
        got, new, old, sim = compare(year, homes, kinds)
        lines += got
        el = new["is_WTC_eligible"]
        amount = sim.tax_benefit_system.parameters(f"{year}-06-01").gov.dwp.tax_credits.working_tax_credit.elements.worker
        wrong = wrong30 = known = 0
        for i, w in enumerate(wants):
            if w is None:
                continue
            known += 1
            if year <= 2024 and abs(el[i] - int(w[0])) > 0.01 and wrong < 10:
                lines.append(f'W {i} {kinds[i]} want {w} got {el[i]} ' + str([[(p.get('age'), round(p['weekly_hours'], 3) if 'weekly_hours' in p else round(p.get('hours_worked', 0) / 52, 3), p.get('working_tax_credit_reported')) for p in f[0]] for f in homes[i][0]]))
            live = year <= 2024
            wrong += (abs(el[i] - int(w[0])) > 0.01) if live else new["working_tax_credit"][i] > 0
            wrong30 += live and abs(new["WTC_worker_element"][i] - int(w[1]) * amount) > 0.01
        lines.append(f"  law: {known} checked, eligible wrong {wrong}, 30h wrong {wrong30}")
    pytest.fail('\n'.join(lines), pytrace=False)
    # named households, 2024
    def named(a, b, pay, child=2, region="LONDON"):
        return ([([{"age": 40, "weekly_hours": a, "employment_income": pay, "working_tax_credit_reported": 3000.0,
                    "child_tax_credit_reported": 3000.0},
                   {"age": 40, "weekly_hours": b, "employment_income": pay}, {"age": child}],
                  {"would_claim_uc": False, "would_claim_pc": False})], {"region": region})
    homes = [named(16.3, 7.7, 0.0, 3), named(16.3, 13.7, 0.0, 3), named(16.3, 7.7, 7500.0),
             named(16.5, 7.5, 7500.0), named(16.3, 7.6, 7500.0), named(16.3, 7.7, 8200.0), named(16.3, 7.7, 7500.0, 2, "WALES")]
    new, _ = values(2024, homes)
    for i in range(len(homes)):
        lines.append(f"  named {i}: " + " ".join(f"{v[:12]}={new[v][i]:.2f}" for v in OUT if new[v][i]))
    # reformed limits, one with half an hour
    P = "gov.dwp.tax_credits.working_tax_credit.min_hours."
    for lim in (28, 24.5):
        reform = Reform.from_dict({P + "couple_with_children": {"2024-01-01.2025-12-31": lim},
                                   P + "default": {"2024-01-01.2025-12-31": lim + 5}}, country_id="uk")
        bad = []
        for t, el, th in ((lim, 1, 0), (lim - 0.1, 0, 0), (lim + 5, 1, 1), (lim + 4.9, 1, 0)):
            homes = [named(k / 10, round(t - k / 10, 4), 0.0) for k in range(160, int(t * 10) + 1)]
            new, _ = values(2024, homes, reform)
            bad.append(f"{t}: {int((new['is_WTC_eligible'] != el).sum())}/{int(((new['WTC_worker_element'] > 0) != th).sum())} of {len(homes)}")
        lines.append(f"  reform {lim}: wrong " + "; ".join(bad))
    pytest.fail("\n".join(lines), pytrace=False)


def split(rng, pence, n):
    cuts = sorted(int(x) for x in rng.integers(0, max(pence, 0) + 1, n - 1))
    return [b - a for a, b in zip([0] + cuts, cuts + [pence])]


FREE = {y: 8_000_00 for y in range(2015, 2021)} | {2021: 9_500_00, 2022: 9_800_00, 2023: 12_500_00,
                                                 2024: 12_500_00, 2025: 12_500_00, 2026: 12_500_00}
SOURCES = ["employment_income", "statutory_sick_pay", "statutory_maternity_pay"]
K20 = ["at", "at", "at", "penny_under", "12p_over", "single_at", "taxed_at", "child_earns", "loss", "random", "zero", "pension_at"]


def family20(rng, year, kind, limit=15_400_00):
    free = FREE[year]
    kids = [{"age": int(rng.choice([2, 2, 2, 1, 3, 6]))} for _ in range(int(rng.integers(1, 4)))]
    target = {"penny_under": limit - 1, "12p_over": limit + 12}.get(kind, limit)
    adults = [{"age": int(rng.integers(26, 59))}, {"age": int(rng.integers(26, 59))}]

    def pay(who, pence, n):
        for name, p in zip(SOURCES, split(rng, pence, n)):
            who[name] = p / 100

    if kind == "single_at":
        # one adult over the tax-free amount: net solved in whole pence for 2024+
        adults = adults[:1]
        if year >= 2024:
            # 2024-26: 28p in the pound off above 12,570 -> gross with whole-pence net
            rate = 28
            gross = 12_570_00 + (target - 12_570_00) * 100 // (100 - rate)
            pay(adults[0], gross, int(rng.integers(1, 4)))
        else:
            pay(adults[0], target, 2)
    elif kind == "taxed_at":
        steps = int(rng.integers(1, 100))
        gross = 12_570_00 + 25 * steps
        net = gross - 7 * steps
        pay(adults[0], gross, 2)
        pay(adults[1], target - net, 2)
    elif kind == "zero":
        pass
    elif kind == "random":
        pay(adults[0], int(rng.integers(0, 1_600_000)), 2)
        pay(adults[1], int(rng.integers(0, 1_200_000)), 2)
    else:
        first = int(rng.integers(target - free, free))
        pay(adults[0], first, int(rng.integers(1, 4)))
        pay(adults[1], target - first, int(rng.integers(1, 4)))
        if kind == "pension_at":
            extra = int(rng.integers(1, 20_000))
            adults[1]["employment_income"] += extra / 100
            adults[1]["employment_income"] = round(adults[1]["employment_income"], 2)
            adults[1]["employee_pension_contributions"] = extra / 100
        if kind == "child_earns":
            kids[0] = {"age": 2}
            kids.append({"age": 16, "employment_income": 500.0})
        if kind == "loss":
            adults[1]["self_employment_income"] = -2000.0
    return adults + kids


def test_f20():
    lines = []
    P = "gov.dfe.targeted_childcare_entitlement.income_limit.universal_credit"
    runs = [(2024, None, 15_400_00), (2026, None, 15_400_00)]
    for year, reform, limit in runs:
        rng = np.random.default_rng(3320 + year)
        homes, kinds = [], []
        for n in range(480):
            kind = K20[n % len(K20)]
            families = [(family20(rng, year, kind, limit), {})]
            if rng.random() < 0.2:
                families.append((family20(rng, year, str(rng.choice(K20)), limit), {}))
            region = REGIONS[int(rng.integers(5))] if rng.random() < 0.3 else "LONDON"
            homes.append((families, {"region": region, "rent": 12000.0, "tenure_type": "RENT_PRIVATELY"}))
            kinds.append(kind + ("+2nd" if len(families) > 1 else ""))
        got, new, old, sim = compare(year, homes, kinds, reform)
        lines += got if reform is None else ["  REFORM 13,250.55"] + got
        met = new["meets_universal_credit_criteria_for_targeted_childcare_entitlement"]
        uc = new["universal_credit"]
        want = {"at": 1, "penny_under": 1, "12p_over": 0, "child_earns": 1, "loss": 1, "pension_at": 1, "taxed_at": 1, "single_at": 1}
        out = []
        for k, w in want.items():
            at = [i for i, x in enumerate(kinds) if x == k and uc[i] > 0]
            out.append(f"{k} {sum(met[i] != w for i in at)}/{len(at)}")
        ind = np.asarray(sim.calculate("uc_individual_earned_income", year), dtype=float)
        cl = np.asarray(sim.calculate("is_uc_assessed_claimant", year))
        eb = np.asarray(sim.calculate("uc_earned_income_before_work_allowance", year, map_to="household"), dtype=float)
        start = 0
        shown = {}
        for i, h in enumerate(homes):
            size = sum(len(f[0]) for f in h[0])
            k = kinds[i]
            if k in want and uc[i] > 0 and met[i] != want[k] and shown.get(k, 0) < 5:
                shown[k] = shown.get(k, 0) + 1
                lines.append(f"W {k} {eb[i]:.3f} " + " | ".join(f"{h[0][0][0][j]['age']}:{ind[start + j]:.2f}:{int(cl[start + j])}:{sum(v for q, v in h[0][0][0][j].items() if q != 'age'):.2f}" for j in range(size)))
            start += size
        lines.append("  unlike the law: " + ", ".join(out))
    home = ([([{"age": 40, "employment_income": 12066.61, "statutory_sick_pay": 411.82},
               {"age": 40, "employment_income": 2921.57}, {"age": 2}], {})],
            {"region": "LONDON", "rent": 12000.0, "tenure_type": "RENT_PRIVATELY"})
    new, _ = values(2026, [home])
    lines.append("  named: " + " ".join(f"{v[:16]}={new[v][0]:.2f}" for v in OUT if new[v][0]))
    pytest.fail("\n".join(lines), pytrace=False)

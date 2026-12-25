"""Throwaway: the premium against a separate reading of the law over drawn homes."""
import warnings
from collections import Counter

import numpy as np
import pytest

from policyengine_uk import Simulation


class Tally(UserWarning):
    pass


NAME = "council_tax_reduction_pensioner_severe_disability_premium"
MAIN = "pension_age_severe_disability_premium"
STATED = "carer_benefit_for_caring_for_this_person"
CSTOP = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
OSTOP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
ASTOP = "would_receive_aa_or_dla_care_but_for_hospital_stay"
NAMED = "is_cared_for_by_carer_benefit_recipient"
RATE = {2015: 61.85, 2016: 61.85, 2017: 62.45, 2018: 64.30, 2019: 65.85, 2020: 66.95, 2021: 67.30, 2022: 69.40, 2023: 76.40, 2024: 81.50, 2025: 82.90, 2026: 86.05}
C = {"CA": "CARERS_ALLOWANCE", "UC": "UNIVERSAL_CREDIT_CARER_ELEMENT", "CSP": "CARER_SUPPORT_PAYMENT"}
O = {"PIP": "PERSONAL_INDEPENDENCE_PAYMENT", "ADP": "ADULT_DISABILITY_PAYMENT", "PADP": "PENSION_AGE_DISABILITY_PAYMENT", "SADLA": "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE"}


def listed(b, n, y):
    if b in ("AA", "DLA", "PIP", "CA"):
        return True
    if b == "UC":
        return y >= (2017 if n == "WALES" else 2016)
    if n == "WALES" or b == "CDP":
        return False
    return n == "SCOTLAND" or y >= {"ADP": 2023, "PADP": 2025, "SADLA": 2026, "CSP": 2025}[b]


def exists(b, y):
    return y >= {"ADP": 2022, "CSP": 2022, "CDP": 2022, "PADP": 2025, "SADLA": 2025}.get(b, 0)


def draw(rng, y, named, exact):
    n = str(rng.choice(["ENGLAND", "SCOTLAND", "WALES"]))
    pay = [b for b in ("AA", "DLA", "PIP", "ADP", "CDP") if exists(b, y)]
    w = np.array([3.0 if b != "CDP" else 0.6 for b in pay]); w /= w.sum()
    care = [b for b in C if exists(b, y)]
    ps = []
    for i in range(2 + int(rng.integers(0, 4))):
        p = dict(age=(80, 78)[i] if i < 2 else int(rng.choice([17, 25, 40, 50])), pay=None, stop=None, cstop=False, says=None, holds=set(), blind=bool(rng.random() < 0.12), named=None, told=True)
        r = rng.random()
        if r < (0.65 if i < 2 else 0.8):
            p["pay"] = str(rng.choice(pay, p=w))
        elif r < 0.95 and i < 2 or r < 0.85:
            p["stop"] = str(rng.choice([b for b in ("AA", "PIP", "ADP", "PADP", "SADLA") if exists(b, y)]))
            p["told"] = bool(exact or rng.random() < 0.6)
        if (p["pay"] or p["stop"]) and rng.random() < (0.4 if i < 2 else 0.1):
            p["cstop"] = True
        if rng.random() < (0.2 if i < 2 else 0.5):
            p["holds"] = {str(b) for b in rng.choice(care, size=int(rng.choice([1, 1, 1, 2])))}
        if p["pay"] or p["cstop"]:
            if exact or rng.random() < 0.4:
                p["says"] = str(rng.choice(care))
        if named:
            p["named"] = bool(p["pay"] and not p["cstop"] and rng.random() < 0.6)
        ps.append(p)
    units = [[0, 1]]
    rest = list(range(2, len(ps)))
    while rest:
        k = 2 if len(rest) > 1 and rng.random() < 0.4 and all(ps[j]["age"] >= 18 for j in rest[:2]) else 1
        units.append(rest[:k]); rest = rest[k:]
    return n, units, ps


def law(n, y, ps, carers):
    """carers: for each person None, or (listed, stopped)."""
    pays = [bool(p["pay"] and listed(p["pay"], n, y)) for p in ps]
    if any(p["age"] >= 18 and not p["blind"] and not pays[i] for i, p in enumerate(ps) if i > 1):
        return 0
    best = 0
    for a, b in ((0, 1), (1, 0)):
        stop = [bool(ps[i]["stop"] and listed(ps[i]["stop"], n, y)) for i in (0, 1)]
        pb = pays[b] or (n == "SCOTLAND" and ps[b]["pay"] == "CDP")
        ta, tb = pays[a] or stop[a], pb or stop[b]
        counted = [carers[i] is not None and carers[i][0] for i in (a, b)]
        if tb:
            if ta and sum(counted) < 2:
                best = max(best, 2 if pays[a] and pb and not sum(counted) else 1)
        elif ps[b]["blind"]:
            if pays[a] and not (counted[0] and not carers[a][1]):
                best = max(best, 1)
    return best


def truths(n, y, ps, named):
    """Premiums under every account that fits what was entered; the second set only
    where no carer is left over who could care for somebody at home."""
    care = [b for b in C if exists(b, y)]
    anyof, full = set(), set()
    # stopped benefits nobody named: PIP or whatever existed
    stops = [[]]
    for p in ps[:2]:
        opts = [p["stop"]] if p["told"] or p["stop"] in (None, "AA") else [b for b in O if exists(b, y)]
        stops = [s + [o] for s in stops for o in opts]
    in_home = [i for i, p in enumerate(ps) if p["holds"]]

    def fits(c, i):
        s = ps[i]["says"]
        return c != i and (s is None or s in ps[c]["holds"])

    def counts(c, i):
        s = ps[i]["says"]
        return listed(s, n, y) if s else any(listed(h, n, y) for h in ps[c]["holds"])

    def rec(i, used, got):
        if i == len(ps):
            left = [c for c in in_home if c not in used]
            whole = not any(fits(c, j) for c in left for j in range(len(ps)) if got[j] == "none" and ps[j]["pay"] and not named)
            for s in stops:
                qs = [dict(p, stop=s[k] if k < 2 else p["stop"]) for k, p in enumerate(ps)]
                v = law(n, y, qs, [None if g == "none" else g for g in got])
                anyof.add(v)
                if whole:
                    full.add(v)
            return
        p = ps[i]
        if p["cstop"]:
            for t in {listed(b, n, y) for b in ([p["says"]] if p["says"] else care)}:
                rec(i + 1, used, got + [(t, True)])
            return
        if named and not p["named"] or not p["pay"]:
            rec(i + 1, used, got + ["none"])
            return
        if named:
            for t in {listed(b, n, y) for b in ([p["says"]] if p["says"] else care)}:
                rec(i + 1, used, got + [(t, False)])
        else:
            rec(i + 1, used, got + ["none"])
            if p["says"]:  # a stated benefit may be paid to somebody outside the home
                rec(i + 1, used, got + [(listed(p["says"], n, y), False)])
        for c in in_home:
            if c not in used and fits(c, i):
                rec(i + 1, used | {c}, got + [(counts(c, i), False)])

    rec(0, frozenset(), [])
    return anyof, full


def facts(p, named):
    f = {"age": p["age"], "is_blind": p["blind"], "aa_category": "HIGHER" if p["pay"] == "AA" else "NONE", "dla_sc_category": "HIGHER" if p["pay"] == "DLA" else "NONE", "pip_dl_category": "STANDARD" if p["pay"] == "PIP" else "NONE",
         "receives_carers_allowance": "CA" in p["holds"], "receives_carer_support_payment": "CSP" in p["holds"], "has_uc_award_with_carer_element": "UC" in p["holds"], CSTOP: p["cstop"], ASTOP: p["stop"] == "AA", OSTOP: p["stop"] in O, "is_claimant_or_partner": True}
    f["adp_daily_living"] = 4000.0 if p["pay"] == "ADP" else 0.0
    f["has_middle_or_higher_cdp_care_award"] = p["pay"] == "CDP"
    if p["stop"] in O and p["told"]:
        f["disability_benefit_stopped_by_hospital_stay"] = O[p["stop"]]
    if p["says"]:
        f[STATED] = C[p["says"]]
    if named:
        f[NAMED] = p["named"]
    return f


def run(homes, y, named):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (n, units, ps) in enumerate(homes):
        for i, p in enumerate(ps):
            s["people"][f"p{h}_{i}"] = {k: {y: v} for k, v in facts(p, named).items()}
        for u, m in enumerate(units):
            s["benunits"][f"b{h}_{u}"] = {"members": [f"p{h}_{i}" for i in m]}
        s["households"][f"h{h}"] = {"members": [f"p{h}_{i}" for i in range(len(ps))], "country": {y: n}, "region": {y: "SOUTH_EAST" if n == "ENGLAND" else n}}
    sim = Simulation(situation=s)
    out = []
    for v in (NAME, MAIN):
        a = dict(zip(s["benunits"], np.asarray(sim.calculate(v, y), dtype=float)))
        out.append([a[f"b{h}_0"] / 52.0 / RATE[y] for h in range(len(homes))])
    return out


def brief(h):
    return f"{h[0]} {h[1]} " + " | ".join(f"{p['age']}{' blind' if p['blind'] else ''} pay={p['pay']} stop={p['stop']}{'' if p['told'] else '?'} {'CSTOP ' if p['cstop'] else ''}says={p['says']} holds={sorted(p['holds'])} {'' if p['named'] is None else 'named' if p['named'] else 'not'}" for p in h[2])


@pytest.mark.parametrize("mode", ["unnamed", "named", "exact"])
@pytest.mark.parametrize("year", range(2015, 2027))
def test_law(year, mode):
    named = mode != "unnamed"
    rng = np.random.default_rng(year * 10 + len(mode))
    homes = [draw(rng, year, named, mode == "exact") for _ in range(1500)]
    new, main = run(homes, year, named)
    tally = Counter(); shown = {}
    for h, a, b in zip(homes, new, main):
        a, b = round(a, 3), round(b, 3)
        any_, full = truths(h[0], year, h[2], named)
        tally["changed"] += a != b
        tally["one truth"] += len(any_) == 1
        if a == b:
            tally["same, but not in law's set"] += a not in any_
            continue
        da, db = [[abs(x - t) for t in sorted(any_)] for x in (a, b)]
        kind = None
        if all(i >= j for i, j in zip(da, db)) and da != db:
            kind = "FURTHER"
        elif a not in any_:
            kind = "OUTSIDE"
        elif a not in full and b in full:
            kind = "NOTFULL"
        elif b in any_ and a in any_:
            tally["both possible, " + ("lower" if a < b else "higher")] += 1
        if len(any_) == 1:
            tally["one truth, changed"] += 1
            tally["one truth, right"] += a in any_
        if kind:
            tally[kind] += 1
            old = shown.get(kind)
            if old is None or len(brief(h)) < len(old):
                shown[kind] = f"{len(h[2])} new {a} main {b} law {sorted(any_)} full {sorted(full)} {brief(h)}"
    warnings.warn(f"LAW {year} {mode}: {dict(tally)}", Tally)
    for k, v in shown.items():
        warnings.warn(f"SHOW {year} {mode} {k}: {v}", Tally)
    assert not tally["FURTHER"] and not tally["OUTSIDE"], shown

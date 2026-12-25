import warnings
from itertools import product

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_old.old_premium import old_ctr_premium
from policyengine_uk.tests.zz_old.patched_premium import patched_ctr_premium

NEW = "council_tax_reduction_pensioner_severe_disability_premium"
MAIN = "pension_age_severe_disability_premium"
SAYS = "carer_benefit_for_caring_for_this_person"
WHICH = "disability_benefit_stopped_by_hospital_stay"
NAMED = "is_cared_for_by_carer_benefit_recipient"
CSTOP = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
AASTOP = "would_receive_aa_or_dla_care_but_for_hospital_stay"
PSTOP = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CA, UC, CSP = "CARERS_ALLOWANCE", "UNIVERSAL_CREDIT_CARER_ELEMENT", "CARER_SUPPORT_PAYMENT"
GETS = {CA: "receives_carers_allowance", UC: "has_uc_award_with_carer_element", CSP: "receives_carer_support_payment"}


class Tally(UserWarning):
    pass


def say(text):
    LINES.append(text)


LINES = []


@pytest.fixture(autouse=True)
def show():
    LINES.clear()
    yield
    if LINES:
        warnings.warn('\n' + '\n'.join(l[i : i + 390] for l in LINES for i in range(0, len(l), 390)), Tally)


def situation(homes, y, reverse=False, **household):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, units, people) in enumerate(homes):
        names = [f"p{i}_{h}" for i in range(len(people))]
        entry = list(zip(names, people))
        for name, p in entry[::-1] if reverse else entry:
            s["people"][name] = {a: {y: b} for a, b in p.items()}
        at = 0
        for u, size in enumerate(units):
            s["benunits"][f"b{h}_{u}"] = {"members": names[at : at + size], "would_claim_uc": {y: False}}
            at += size
        s["households"][f"h{h}"] = {
            "members": names,
            "country": {y: nation},
            "region": {y: "SOUTH_EAST" if nation == "ENGLAND" else nation},
            **{k: {y: v} for k, v in household.items()},
        }
    return s


def run(homes, y, names=(NEW, "old_ctr_premium", "patched_ctr_premium", MAIN), reverse=False, reform=None, **household):
    s = situation(homes, y, reverse, **household)
    sim = Simulation(situation=s, reform=reform)
    for v in (old_ctr_premium, patched_ctr_premium):
        if v.__name__ not in sim.tax_benefit_system.variables:
            sim.tax_benefit_system.add_variable(v)
    out = []
    for v in names:
        a = dict(zip(s["benunits"], np.asarray(sim.calculate(v, y))))
        out.append([float(a[f"b{h}_0"]) for h in range(len(homes))])
    return out


def old(age, **k):
    return {"age": age, "aa_category": "HIGHER", "state_pension": 14000, NAMED: False, **k}


def res(**k):
    return {"age": 40, "pip_dl_category": "STANDARD", NAMED: False, **k}


KW = dict(council_tax=2000, tenure_type="OWNED_OUTRIGHT", savings=0)
SPARE = [(CA, CSP, [(1, CA), (1, CSP)]), (None, CSP, [(0, CSP), (1, CA), (1, CA)]), (None, CSP, [(1, CSP), (1, CA), (0, CA)])]


def test_ring_with_spare():
    for nation, y in (("ENGLAND", 2023), ("ENGLAND", 2024), ("WALES", 2026)):
        homes = []
        for patient, partner, residents in SPARE:
            people = [old(80, **{CSTOP: True, **({GETS[patient]: True} if patient else {})}), old(78, **{GETS[partner]: True, NAMED: True})]
            for k, (named, award) in enumerate(residents):
                people.append({**res(**{GETS[award]: True, NAMED: bool(named)}), "age": 60 - 10 * k})
            homes.append((nation, [2] + [1] * len(residents), people))
        got = [[round(v, 2) for v in g] for g in run(homes, y, **KW)]
        flip = [round(v, 2) for v in run(homes, y, reverse=True, **KW)[0]]
        say(f"SPARE {nation} {y}: new {got[0]} reversed {flip} pushed {got[1]} patched {got[2]} main {got[3]}")
        for h in homes:
            s = situation([h], y, **KW)
            say(f"SPARE CTR {nation} {y}: {float(Simulation(situation=s).calculate('council_tax_reduction', y)[0]):.2f}")


def test_before_listed():
    for nation, y in (("ENGLAND", 2015), ("SCOTLAND", 2015), ("WALES", 2016), ("ENGLAND", 2016), ("WALES", 2017)):
        p = {"state_pension": 11000}
        couple = [{**old(80, **{CSTOP: True}), **p}, {**old(78, **{NAMED: True}), **p}]
        c, d = res(**{GETS[CA]: True}), res(**{GETS[UC]: True, NAMED: True})
        homes = [(nation, [2, 2], [*couple, c, d]), (nation, [2, 1, 1], [*couple, c, d]), (nation, [2, 2], [*couple, c, {**d, NAMED: False}])]
        got = [[round(v, 2) for v in g] for g in run(homes, y, **KW)]
        say(f"BEFORE {nation} {y}: new {got[0]} pushed {got[1]} patched {got[2]} main {got[3]}")
        for k, h in enumerate(homes[:2]):
            say(f"BEFORE CTR {k} {nation} {y}: files {ctr(h, y):.2f}, main {ctr(h, y, got[3][k]):.2f}")


def ctr(home, y, premium=None):
    s = situation([home], y, **KW)
    if premium is not None:
        s["benunits"]["b0_0"][NEW] = {y: premium}
    return float(Simulation(situation=s).calculate("council_tax_reduction", y)[0])


def test_spare_ctr():
    for nation, y in (("ENGLAND", 2023), ("WALES", 2026)):
        for patient, partner, residents in SPARE:
            people = [old(80, **{CSTOP: True, **({GETS[patient]: True} if patient else {})}), old(78, **{GETS[partner]: True, NAMED: True})]
            for k, (named, award) in enumerate(residents):
                people.append({**res(**{GETS[award]: True, NAMED: bool(named)}), "age": 60 - 10 * k})
            h = (nation, [2] + [1] * len(residents), people)
            m = run([h], y, **KW)
            say(f"SPARE CTR {nation} {y}: files {ctr(h, y):.2f}, with main's premium {m[3][0]:.2f}: {ctr(h, y, m[3][0]):.2f}")


def test_report_homes():
    for nation, y in product(("ENGLAND", "SCOTLAND", "WALES"), (2015, 2016, 2017)):
        def pair(pension, stopped):
            return [{"age": 80, "aa_category": "HIGHER", "state_pension": pension, CSTOP: True, SAYS: stopped}, {"age": 78, "aa_category": "HIGHER", "state_pension": pension}]
        homes = [(nation, [2, 1], [*pair(11000, CA), {"age": 40, "dla_sc_category": "HIGHER", GETS[UC]: True}]), (nation, [2], pair(14000, UC))]
        kw = dict(council_tax=2000, tenure_type="OWNED_OUTRIGHT", savings=0)
        ctr = [float(Simulation(situation=situation([h], y, **kw)).calculate("council_tax_reduction", y)[0]) for h in homes]
        got = run(homes, y, **kw)
        say(f"P1 {nation} {y}: CTR {[round(c, 2) for c in ctr]} premium {got[0]} pushed {got[1]} main {got[3]}")


def test_reform_and_amounts():
    base = lambda **k: ("WALES", [2, 1], [old(80, **{AASTOP: True, "aa_category": "NONE"}), old(78, **k), res()])
    single = 86.05 * 52
    reform = {"gov.dwp.disability_premia.severe_single": {"2020-01-01.2030-12-31": 100}}
    got = run([base()], 2026, reform=reform)
    say(f"REFORM rate 100: {got}")
    P = "gov.local_authorities.council_tax_reduction.pensioners.severe_disability_premium_counts_uc_carer_element."
    uc = ("ENGLAND", [2, 1], [old(80, **{CSTOP: True, SAYS: CA}), old(78), res(**{GETS[UC]: True})])
    uc[2][1].pop(NAMED), uc[2][0].pop(NAMED), uc[2][2].pop(NAMED)
    say(f"REFORM element off 2026: {run([uc], 2026)} -> {run([uc], 2026, reform={P + 'england': {'2020-01-01.2030-12-31': False}})}")
    say(f"REFORM element on 2015: {run([uc], 2015)} -> {run([uc], 2015, reform={P + 'england': {'2010-01-01.2030-12-31': True}})}")
    for income in (0, -5000, 1e6):
        h = base(self_employment_income=income)
        h[2][0]["state_pension"] = h[2][1]["state_pension"] = 0
        got = run([h], 2026)
        assert got[0][0] == pytest.approx(single, abs=0.01)


# ---- drawn worlds, with the truth known, against the law written out separately ----
def listed_carer(b, nation, y):
    if b == CA:
        return True
    if b == UC:
        return y >= (2017 if nation == "WALES" else 2016)
    return nation == "SCOTLAND" or (nation == "ENGLAND" and y >= 2025)


def listed_dis(b, nation, y, partner=False):
    return {
        "AA": True, "DLA": True, "PIP": True, "NONE": False,
        "ADP": nation == "SCOTLAND" or (nation == "ENGLAND" and y >= 2023),
        "PADP": nation == "SCOTLAND" or (nation == "ENGLAND" and y >= 2025),
        "SADLA": nation == "SCOTLAND" or (nation == "ENGLAND" and y >= 2026),
    }[b]


def law(nation, y, people, cared):
    """Rates for the first couple. cared: the listed paid carer yes/no of each partner."""
    couple, others = people[:2], people[2:]
    ld = lambda b: listed_dis(b, nation, y)
    if any(p["age"] >= 18 and not ld(p["gets"]) and not p["blind"] for p in others):
        return 0
    actual = [ld(p["gets"]) for p in couple]
    deemed = [a or ld(p["lost"]) for a, p in zip(actual, couple)]
    stopped = [p["lostcarer"] is not None and listed_carer(p["lostcarer"], nation, y) for p in couple]
    if all(deemed):
        n = sum(c or s for c, s in zip(cared, stopped))
        only = not (all(actual) and sum(cared) + 0 < 2) or not all(actual)
        if n == 2:
            return 0
        return 1 if n == 1 or not all(actual) else 2
    for i in (0, 1):
        if not deemed[1 - i] and couple[1 - i]["blind"] and actual[i] and not cared[i]:
            return 1
    return 0


def draw(rng, y):
    nation = str(rng.choice(["ENGLAND", "SCOTLAND", "WALES"], p=[0.35, 0.2, 0.45]))
    n = 2 + int(rng.choice([0, 1, 2, 3], p=[0.1, 0.3, 0.35, 0.25]))
    units = [2] + ([2] + [1] * (n - 4) if n >= 4 and rng.random() < 0.3 else [1] * (n - 2))
    people = []
    for i in range(n):
        modern = ["ADP"] if y >= 2022 else []
        p = {"age": int(rng.integers(67, 90)) if i < 2 else int(rng.integers(20, 60)), "blind": bool(rng.random() < 0.06), "lost": "NONE", "lostcarer": None, "award": None, "carer": None}
        p["gets"] = str(rng.choice(["AA" if i < 2 else "DLA", "PIP", "NONE", *modern], p=[0.45, 0.4, 0.15] if not modern else [0.4, 0.35, 0.1, 0.15]))
        if i < 2 and rng.random() < 0.35:
            p["lost"], p["gets"] = str(rng.choice(["AA", "PIP", *(["ADP", "PADP", "SADLA"] if y >= 2025 else modern)])), "NONE"
        if rng.random() < 0.45:
            p["award"] = str(rng.choice([CA, *([UC] if i > 1 else []), *([CSP] if y >= 2023 else [])]))
        people.append(p)
    if rng.random() < 0.6 and (people[0]["gets"] != "NONE" or people[0]["lost"] != "NONE"):
        people[0]["lostcarer"] = str(rng.choice([CA, UC, *([CSP] if y >= 2023 else [])]))
    # Who cares for whom.
    free = [i for i, p in enumerate(people) if p["gets"] != "NONE" and p["lostcarer"] is None]
    for i in rng.permutation(n):
        if people[i]["award"] and rng.random() < 0.8:
            can = [t for t in free if t != i]
            if can:
                t = int(rng.choice(can))
                free.remove(t)
                people[t]["carer"] = people[i]["award"]
    for t in free:
        if rng.random() < 0.15:
            people[t]["carer"] = str(rng.choice([CA, UC, *([CSP] if y >= 2023 else [])]))
    return nation, units, people


def entry(nation, units, people, mode, rng):
    out = []
    for p in people:
        q = {
            "age": p["age"], "is_blind": p["blind"], "is_claimant_or_partner": True,
            "aa_category": "HIGHER" if p["gets"] == "AA" else "NONE",
            "dla_sc_category": "HIGHER" if p["gets"] == "DLA" else "NONE",
            "pip_dl_category": "STANDARD" if p["gets"] == "PIP" else "NONE",
            "adp_daily_living_category": "STANDARD" if p["gets"] == "ADP" else "NONE",
            AASTOP: p["lost"] == "AA", PSTOP: p["lost"] not in ("AA", "NONE"), CSTOP: p["lostcarer"] is not None,
            **{v: p["award"] == k for k, v in GETS.items()},
        }
        if PSTOP and p["lost"] not in ("AA", "NONE"):
            q[WHICH] = {"PIP": "PERSONAL_INDEPENDENCE_PAYMENT", "ADP": "ADULT_DISABILITY_PAYMENT", "PADP": "PENSION_AGE_DISABILITY_PAYMENT", "SADLA": "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE"}[p["lost"]]
        if p["lostcarer"]:
            q[SAYS] = p["lostcarer"]
        if mode != "none":
            q[NAMED] = p["carer"] is not None
            if p["carer"] and (mode == "full" or mode == "some" and rng.random() < 0.4):
                q[SAYS] = p["carer"]
        out.append(q)
    return nation, units, out


def full_matches(people, wanted, stated, nation, y):
    """Which (partner 0, partner 1) carers the fullest assignments give, with as many listed ones as any: a set of pairs."""
    n = len(people)
    best, pairs = None, set()
    def rec(k, used, got):
        nonlocal best, pairs
        if k == len(wanted):
            score = (sum(stated[t] is not None for t in got), len(got))
            pair = tuple(got[t] if t in got else None for t in (0, 1))
            lst = sum(listed_carer(b, nation, y) for b in got.values())
            key = frozenset(got), lst
            if best is None or score > best:
                best, pairs = score, set()
            if score == best:
                pairs.add((pair, key))
            return
        t = wanted[k]
        for c in range(n):
            b = people[c]["award"]
            if b and c != t and c not in used and stated[t] in (None, b):
                rec(k + 1, used | {c}, {**got, t: b})
        rec(k + 1, used, got)
    rec(0, frozenset(), {})
    return pairs


def unnamed_worlds(nation, y, people):
    """Laws under every way in which as many as possible of the home's carers care for someone in it."""
    can = [i for i, p in enumerate(people) if p["gets"] != "NONE" and p["lostcarer"] is None]
    carers = [i for i, p in enumerate(people) if p["award"]]
    out = {}
    def rec(k, used):
        if k == len(carers):
            cared = [i in used and listed_carer(used[i], nation, y) for i in (0, 1)]
            out.setdefault(len(used), set()).add(law(nation, y, people, cared))
            return
        c = carers[k]
        for t in can:
            if t != c and t not in used:
                rec(k + 1, {**used, t: people[c]["award"]})
        rec(k + 1, used)
    rec(0, {})
    return out[max(out)]


def brief(home):
    nation, units, people = home
    return f"{nation} {units} " + " | ".join(f"{p['age']}{' blind' if p['blind'] else ''} {p['gets']} lost={p['lost']} lostcarer={(p['lostcarer'] or '-')[:9]} award={(p['award'] or '-')[:9]} carer={(p['carer'] or '-')[:9]}" for p in people)


@pytest.mark.parametrize("mode", ["full", "some", "named", "none"])
@pytest.mark.parametrize("y", [2015, 2016, 2017, 2023, 2025, 2026])
def test_law(y, mode):
    rng = np.random.default_rng(y * 10 + len(mode))
    homes = [draw(rng, y) for _ in range(4000)]
    entered = [entry(*h, mode, rng) for h in homes]
    new, pushed, patched, main = run(entered, y)
    again = run(entered, y, reverse=True)[0]
    singles = {2015: 61.85, 2016: 61.85, 2017: 62.45, 2023: 76.40, 2025: 82.90, 2026: 86.05}
    s = singles[y] * 52
    c = dict(differs=0, right=0, further=0, further_patched=0, nearer=0, guess=0, guess_patched=0, order=0, wrong_reached=0)
    shown = 0
    for h, home in enumerate(homes):
        nation, units, people = home
        truth = law(nation, y, people, [p["carer"] is not None and listed_carer(p["carer"], nation, y) for p in people[:2]]) * s
        dn, dm, dp = abs(new[h] - truth), abs(main[h] - truth), abs(patched[h] - truth)
        c["order"] += new[h] != again[h]
        c["differs"] += abs(new[h] - main[h]) > 0.5
        c["right"] += dn < 1
        c["nearer"] += dn < dm - 1
        c["further_patched"] += dp > dm + 1
        if dn > dm + 1:
            c["further"] += 1
            if mode == "full" and shown < 3:
                shown += 1
                say(f"FAR {y} {mode}: new {new[h]:.0f} main {main[h]:.0f} law {truth:.0f} {brief(home)}")
        if mode == "none":
            laws = unnamed_worlds(nation, y, people)
            a = min(abs(new[h] - v * s) for v in laws)
            b = min(abs(main[h] - v * s) for v in laws)
            if a > b + 1:
                c["guess"] += 1
                if shown < 4:
                    shown += 1
                    say(f"UNNAMED {y}: new {new[h]:.0f} pushed {pushed[h]:.0f} main {main[h]:.0f} laws {sorted(laws)} truth {truth:.0f} {brief(home)}")
        if mode in ("named", "some", "full") and new[h] < main[h] - 1:
            e = entered[h][2]
            wanted = [i for i, q in enumerate(e) if q[NAMED] and not q[CSTOP]]
            stated = {i: e[i].get(SAYS) for i in wanted}
            options = full_matches(people, wanted, stated, nation, y)
            most = max(k[1] for _, k in options)
            sets = {}
            for pair, k in options:
                if k[1] == most:
                    cared = [(b is not None and listed_carer(b, nation, y)) or (i in wanted and b is None and listed_carer(stated[i] or CA, nation, y)) for i, b in enumerate(pair)]
                    sets.setdefault(k[0], set()).add(law(nation, y, people, cared) * s)
            best = max(max(v) for v in sets.values())
            if best > new[h] + 1:
                c["guess"] += 1
                c["guess_patched"] += best > patched[h] + 1
                if shown < 2:
                    shown += 1
                    say(f"GUESS {y} {mode}: new {new[h]:.0f} patched {patched[h]:.0f} pushed {pushed[h]:.0f} main {main[h]:.0f} truth {truth:.0f} {brief(home)}")
    say(f"LAW {y} {mode}: {c}")

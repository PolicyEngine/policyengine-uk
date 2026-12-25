"""Throwaway comparison of main with two fixes over drawn households. Not for merging."""

import base64
import json
import os
import random
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

MAIN = "f02a1167446f07a0e900d8ca93f1c337a1764dbe"
EX = "coronavirus_critical_worker_extra_income"
P = [
    f"targeted_childcare_earned_income_{x}_assessment_period"
    for x in ("latest", "second_latest", "third_latest")
]
MET = "meets_universal_credit_criteria_for_targeted_childcare_entitlement"
OUT = [
    "tax_free_childcare",
    "tax_free_childcare_without_universal_credit",
    "extended_childcare_entitlement",
    "targeted_childcare_entitlement",
    "universal_childcare_entitlement",
    "universal_credit",
    "childcare_grant",
    "child_benefit",
    "council_tax_reduction",
    "wales_childcare_offer",
    "scottish_child_payment",
    MET,
]
HOUSE = ["household_net_income", "hbai_household_net_income", "gov_spending"]
REGIONS = ["LONDON", "SOUTH_EAST", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
YEARS = [2018, 2020, 2026]


def ad(pay, **k):
    return {"age": 35, "employment_income": pay, "is_claimant_or_partner": True, **k}


def ch(y, age=3, **k):
    return {
        "age": age,
        "date_of_birth": (y - age) * 10_000 + 115,
        "childcare_expenses": 10_000,
        "is_claimant_or_partner": False,
        **k,
    }


def u(people, **k):
    return {"people": people, "bu": k}


def per(*a):
    return dict(zip(P, a))


def named(y):
    st = dict(
        would_claim_childcare_grant=True,
        childcare_grant_full_time_student=True,
        childcare_grant_student_finance_eligible=True,
        childcare_grant_assessed_dependants_income=0,
        is_parent=True,
        current_education="TERTIARY",
        age=24,
    )
    r = {"region": "LONDON", "rent": 12_000, "tenure_type": "RENT_PRIVATELY"}
    return [
        ({"region": "LONDON"}, [u([ad(110_000, **{EX: 15_000}), ch(y)])]),
        ({"region": "LONDON"}, [u([dict(ad(110_000, **{EX: 15_000}), **st), ch(y)])]),
        ({"region": "LONDON"}, [u([ad(110_000, **{EX: 15_000}), ch(y)], would_claim_universal_childcare=False)]),
        (r, [u([ad(12_000), ch(y, 2)], **per(1_400, 1_400, 1_400))]),
        (r, [u([ad(20_000), ch(y, 2)], **per(1_000, 1_600, 1_600))]),
        (r, [u([ad(12_000), ad(0), ch(y, 2)], **per(1_400, 1_400, 1_400))]),
        (r, [u([ad(20_000), ad(0), ch(y, 2)], **per(1_000, 1_600, 1_600))]),
        (r, [u([ad(9_000), ch(y, 2)], **per(1_400, 1_400, 1_400))]),
        ({"region": "LONDON"}, [u([ad(110_000, **{EX: 15_000}), ch(y, 11, date_of_birth=(y - 11) * 10_000 + 301)])]),
        ({"region": "LONDON"}, [u([ad(110_000, **{EX: 15_000}), ch(y, 0, date_of_birth=y * 10_000 + 1005)])]),
        ({"region": "LONDON"}, [u([ad(110_000, **{EX: 15_000}), ch(y, 0, date_of_birth=y * 10_000 + 1005, childcare_expenses=2_000)])]),
    ]


def draw(rng, y):
    h = {
        "region": rng.choice(REGIONS + ["LONDON"] * 4),
        "rent": rng.choice([0, 6_000, 12_000, 30_000]),
        "tenure_type": "RENT_PRIVATELY",
    }
    units = []
    for _ in range(rng.choice([1, 1, 1, 2])):
        rich = rng.random() < (0.75 if y == 2020 else 0.35)
        people = []
        for _ in range(rng.choice([1, 2])):
            pay = (
                rng.choice([0, 30_000, 99_000, 100_000, 100_000.01, 101_000, 105_000, 110_000, 110_000, 120_000, 120_000, 125_000, 140_000, 149_999.99, 150_000, 150_000.01, 155_000, 170_000])
                if rich
                else rng.choice([0, 0, 5_000, 9_000, 12_000, 15_000, 18_000, 20_000, 24_000, 30_000])
            )
            a = ad(pay, age=rng.choice([19, 24, 35, 50]))
            if rng.random() < 0.65:
                a[EX] = rng.choice([0, 0.01, 1_000, 5_000, 9_999.99, 10_000, 10_000.01, 15_000, 20_000, 25_000, 50_000, 60_000, 200_000, -5_000])
            for name, pr, vals in (
                ("self_employment_income", 0.15, [-5_000, 5_000, 20_000]),
                ("personal_pension_contributions", 0.15, [5_000, 20_000]),
                ("gift_aid", 0.1, [1_000, 5_000]),
                ("savings_interest_income", 0.1, [500, 8_000]),
                ("carers_allowance", 0.08, [3_500]),
                ("tax_free_childcare_qualifying_temporary_absence", 0.08, [True]),
                ("is_disabled_for_benefits", 0.05, [True]),
                ("would_claim_childcare_grant", 0.05, [True]),
                ("childcare_grant_full_time_student", 0.05, [True]),
            ):
                if rng.random() < pr:
                    a[name] = rng.choice(vals)
            people.append(a)
        for _ in range(rng.choice([0, 1, 1, 1, 2, 3])):
            age = rng.choice([0, 1, 2, 2, 2, 3, 3, 3, 4, 7, 10, 11, 14])
            md = rng.choice([115, 331, 401, 402, 720, 831, 901, 902, 1231][: 9 if age else 8])
            c = ch(y, age, date_of_birth=(y - age) * 10_000 + md)
            # Age at the middle of the year.
            c["age"] = max(age - (md > 1005), 0)
            c["childcare_expenses"] = rng.choice([-2_000, 0, 1_000, 4_000, 10_000, 20_000])
            if rng.random() < 0.1:
                c["is_disabled_for_benefits"] = True
            if rng.random() < 0.1:
                c[EX] = 15_000
            if rng.random() < 0.05:
                c["is_child_parental_leave_is_for"] = True
            people.append(c)
        bu = {}
        if rng.random() < 0.6:
            bu = per(
                *[
                    rng.choice([-1, 0, 0, 500, 1_000, 1_166.67, 1_283.33, 1_283.34, 1_283.34, 1_283.35, 1_283.33, 1_400, 1_600, 2_566.67, 2_566.68, 3_850, 3_850.01, -0.5])
                    for _ in range(rng.choice([1, 2, 3, 3]))
                ]
            )
        for name in ("would_claim_universal_childcare", "would_claim_targeted_childcare", "would_claim_tfc", "would_claim_extended_childcare"):
            if rng.random() < 0.07:
                bu[name] = False
        units.append(u(people, **bu))
    return h, units


def worker(spec, limit, out):
    import numpy as np
    from policyengine_core.reforms import Reform

    import policyengine_uk
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    y = 2020 if spec > 3000 else spec
    rng = random.Random(spec)
    homes = named(y) + [draw(rng, y) for _ in range(4)]
    people, bus, hhs, recs = {}, {}, {}, []
    known = system.variables
    keep = lambda d: {k: {y: v} for k, v in d.items() if k in known}
    for i, (h, units) in enumerate(homes):
        mem = []
        for b, unit in enumerate(units):
            ns = [f"p{i}_{b}_{j}" for j in range(len(unit["people"]))]
            for n, a in zip(ns, unit["people"]):
                people[n] = keep(a)
            bus[f"b{i}_{b}"] = {"members": ns, **keep(unit["bu"])}
            mem += ns
            recs.append((i, h, unit))
        hhs[f"h{i}"] = {"members": mem, **keep(h)}
    reform = None
    tfc = "gov.hmrc.tax_free_childcare.income."
    ext = "gov.dfe.extended_childcare_entitlement.income."
    span = "2015-01-01.2030-12-31"
    changes = {}
    if limit in (1, 3):
        top = {1: 150_000, 3: 130_000}[limit]
        changes = {tfc + "income_limit": {span: top}, ext + "limit": {span: top}}
    if limit == 2:
        changes = {
            tfc + "income_limit": {span: 90_000},
            ext + "limit": {span: 90_000},
            tfc + "critical_worker_income_limit": {span: 130_000},
            ext + "critical_worker_limit": {"2020-09-01.2030-12-31": 130_000},
            tfc + "critical_worker_declaration_periods": {span: 2},
            "gov.dfe.targeted_childcare_entitlement.income_limit.assessment_periods.latest": {span: 1_400},
        }
    if limit == 4:
        changes = {tfc + "income_limit": {span: 90_000}, ext + "limit": {span: 90_000}}
    if changes:
        reform = Reform.from_dict(changes, country_id="uk")
    s = Simulation(situation={"people": people, "benunits": bus, "households": hhs}, reform=reform)
    res = {v: np.asarray(s.calculate(v, y, map_to="benunit"), dtype=float).tolist() for v in OUT if v in known}
    hh = {v: np.asarray(s.calculate(v, y), dtype=float).tolist() for v in HOUSE}
    ani = np.asarray(s.calculate("adjusted_net_income", y), dtype=float).tolist()
    uc = np.asarray(s.calculate("universal_credit", y), dtype=float).tolist()
    json.dump(dict(where=policyengine_uk.__file__, y=y, recs=recs, res=res, hh=hh, ani=ani, uc=uc), open(out, "w"))


def cents(v):
    import numpy as np

    return round(float(np.float32(v)) * 100)


def law_met(unit, y, first=128334):
    """SI 2014/2147 reg. 1(4) to (6), or None where no latest amount."""
    a = [unit["bu"].get(k, -1) for k in P]
    if a[0] < 0 or y < 2018:
        return None
    total = 0
    for v, lim in zip(a, (first, 256667, 385000)):
        if v < 0:
            return False
        total += round(Decimal(str(v)) * 100)
        if total <= lim:
            return True
    return False


def test_probe(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    repo = Path(__file__).resolve().parents[2]
    sh = lambda c: subprocess.run(c, shell=True, check=True, cwd=repo)
    sh(f"git fetch -q --depth 1 https://github.com/PolicyEngine/policyengine-uk.git {MAIN}")
    sh(f"git archive {MAIN} policyengine_uk pyproject.toml | tar x -C {old}")
    me = tmp_path / "probe.py"
    me.write_text(Path(__file__).read_text())

    def run(job):
        spec, kind = job
        out = tmp_path / f"{spec}_{kind}.json"
        root = repo if kind in ("fix", "ref") else old
        r = subprocess.run(
            [sys.executable, str(me), str(spec), str(dict(main=0, fix=0, wide=1, ref=2, wide3=3, main4=4)[kind]), str(out)],
            env=dict(os.environ, PYTHONPATH=str(root)),
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if r.returncode:
            raise RuntimeError(r.stderr[-1500:])
        return json.load(open(out))

    twenties = [s for s in YEARS if s == 2020 or s > 3000]
    jobs = [(s, k) for s in YEARS for k in ("main", "fix")]
    jobs += [(s, "wide") for s in twenties]
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(run, jobs)))
    import collections

    T, X = "tax_free_childcare", "extended_childcare_entitlement"
    lines, odd, tally = [], [], collections.Counter()
    worst, best = collections.defaultdict(float), collections.defaultdict(float)

    def compare(s, m, f, w, lo, hi, periods, first, label):
        y, k = f["y"], 0
        for i, (h, home, unit) in enumerate(f["recs"]):
            folk = unit["people"]
            ani = f["ani"][k : k + len(folk)]
            k += len(folk)
            r = {v: (m["res"][v][i], f["res"][v][i]) for v in f["res"]}
            d = {v: x for v, x in r.items() if abs(x[1] - x[0]) > 0.006}
            hh = {v: f["hh"][v][h] - m["hh"][v][h] for v in HOUSE}
            say = lambda why: odd.append(f"{label}{s} h{h} {why} {[(a.get('age'), a.get('employment_income'), a.get(EX), a.get('date_of_birth')) for a in folk]} {unit['bu']} ani{[round(a, 2) for a in ani]} {({v: (round(a), round(b)) for v, (a, b) in d.items()})} {home['region']}"[:395])
            law = law_met(unit, y, first)
            want = m["res"][MET][i] if law is None else float(law and m["uc"][i] > 0)
            tally[label + "met checked"] += law is not None
            if want != r[MET][1]:
                say("MET")
            both = [(cents(a), cents(p.get(EX, 0))) for a, p in zip(ani, folk) if p["is_claimant_or_partner"]]
            L, H = lo * 100, hi * 100
            needs = any(a > L for a, _ in both)
            ok_t = all(a <= L or (y == 2020 and a <= H and a - max(e, 0) <= L) for a, e in both)
            ok_x = all(a <= L or (y == 2020 and a <= H and 2 * max(e, 0) > a - L) for a, e in both)
            if w:
                exp = r[T][0] if not needs else (periods / 4 * w["res"][T][i] if ok_t else 0)
                tally[label + "TFC " + ("ordinary" if not needs else "allowed" if ok_t else "refused") + (" >0" if exp > 0 else "")] += 1
                if abs(exp - r[T][1]) > 0.02:
                    say(f"TFC want {exp:.2f} got {r[T][1]:.2f}")
                allt = later = 0
                for p in folk:
                    b = p.get("date_of_birth", 0)
                    for start in (20200401, 20200901, 20210101) if b else ():
                        school = start >= 20200901 and b + 40_000 < 20200901
                        in_term = b + 30_000 < start and not school and b + 50_000 >= 20200401
                        allt += in_term
                        later += in_term and start > 20200401
                exp = r[X][0] if not needs else (w["res"][X][i] * later / max(allt, 1) if ok_x else 0)
                tally[label + "hours " + ("ordinary" if not needs else "allowed" if ok_x else "refused") + (" >0" if exp > 0 else "")] += 1
                if abs(exp - r[X][1]) > 0.02:
                    say(f"HOURS want {exp:.2f} got {r[X][1]:.2f} terms {later}/{allt}")
            cause = ("critical " if needs and (ok_t or ok_x) else "") + ("reports" if law is not None else "")
            if (d or max(map(abs, hh.values())) > 0.02) and label == "":
                units = sum(1 for z in f["recs"] if z[0] == h)
                if units == 1 or d:
                    care = sum(r[v][1] - r[v][0] for v in (T, X, "targeted_childcare_entitlement", "universal_childcare_entitlement"))
                    net = hh["household_net_income"] if units == 1 else 0
                    key = (y if y in (2018, 2019, 2020, 2026) else "other", cause or "NO CAUSE", "met " + ("+" if r[MET][1] > r[MET][0] else "-" if r[MET][1] < r[MET][0] else "0"), "care " + ("+" if care > 0.02 else "-" if care < -0.02 else "0"), "net " + ("+" if net > 0.02 else "-" if net < -0.02 else "0"), "" if units == 1 else "2 units")
                    tally[key] += 1
                    kids = max(sum(1 for p in folk if p.get("date_of_birth")), 1)
                    worst[y] = min(worst[y], care / kids)
                    best[y] = max(best[y], care / kids)
                    if not cause or (cause == "critical " and (care < -0.02 or net < -0.02)) or set(d) - {T, X, MET, "targeted_childcare_entitlement", "universal_childcare_entitlement", "tax_free_childcare_without_universal_credit"}:
                        say("LOOK net %.2f" % net)

    for s in YEARS:
        compare(s, got[s, "main"], got[s, "fix"], got.get((s, "wide")), 100_000, 150_000, 3, 128334, "")
    for s in (2018, 2020, 2026):
        m, f = got[s, "main"], got[s, "fix"]
        for i in range(11):
            lines.append(f"{s} named{i} " + " ".join(f"{v[:22]}:{m['res'][v][i]:.2f}>{f['res'][v][i]:.2f}" for v in m["res"] if m["res"][v][i] or f["res"][v][i]) + f" net {m['hh'][HOUSE[0]][i]:.2f}>{f['hh'][HOUSE[0]][i]:.2f}")
    lines += [f"{v} {k}" for k, v in sorted(tally.items(), key=lambda z: str(z[0]))]
    lines.append(f"worst a child {({k: round(v, 2) for k, v in worst.items()})} best {({k: round(v, 2) for k, v in best.items()})}")
    kinds = collections.Counter(o.split()[2] for o in odd)
    room = 82 - len(lines)
    lines = lines[-60:] if room < 20 else lines
    import pytest

    pytest.fail("\n".join([str(dict(kinds))] + lines + odd[: max(room, 20)]), pytrace=False)


if __name__ == "__main__":
    worker(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])

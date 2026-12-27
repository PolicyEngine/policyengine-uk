"""Throwaway tables of made-up homes: not for merging. Fails on purpose.

Each table runs the same homes on main 6c03859, on the pull request as it was
and on the files under test."""

import collections
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
BEFORE = "477a362feee62bf52ab6915e896eff4a87323ead"
ROOT = Path(__file__).resolve().parents[2]
WORK = Path(tempfile.gettempdir()) / "zz-v1"
TOP = "extended_childcare_entitlement_per_child"
GROSS = "extended_childcare_entitlement_total_per_child"
TARGET = "targeted_childcare_entitlement"
UNIVERSAL = "universal_childcare_entitlement"
OUTS = [TOP, GROSS, TARGET, UNIVERSAL]
HOME = ["household_net_income", "household_benefits", "gov_spending", "gov_balance"]
SAME = ["household_tax", "tax_free_childcare", "universal_credit", "child_benefit", "pension_credit", "income_tax"]
ANSWER = "foster_parent_work_agreed_for_free_hours"
LA = "is_looked_after_by_local_authority"
AGREED = "foster_child_work_agreed_for_free_hours"
LEAVE = "tax_free_childcare_qualifying_temporary_absence"
START = "tax_free_childcare_self_employment_start_up_period"
CAUSE = "is_child_parental_leave_is_for"
UNABLE = "uc_limited_capability_for_WRA"
ENGLAND = ["LONDON", "NORTH_EAST", "SOUTH_EAST", "EAST_MIDLANDS"]
OTHER = ["WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def compute(job):
    """Run homes = [[family, ...], ...]; family = [person facts]."""
    import numpy as np

    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    known = system.variables
    year = job["year"]

    class Weeks(Reform):
        def apply(self):
            class statutory_maternity_pay(Variable):
                def formula(person, period, parameters):
                    return 6 * 0.9 * person("raw_person_weight", period)

            self.update_variable(statutory_maternity_pay)

    people, bens, hhs, order = {}, {}, {}, []
    for h, (region, families) in enumerate(job["homes"]):
        all_members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for n, facts in zip(names, family):
                people[n] = {k: {year: v} for k, v in facts.items() if k in known or k.startswith("zz_")}
            bens[f"b{h}_{f}"] = {"members": names}
            all_members += names
        hhs[f"h{h}"] = {"members": all_members, "region": {year: region}}
        order.append(all_members)
    sim = Simulation(
        situation={"people": people, "benunits": bens, "households": hhs},
        reform=Weeks if job.get("weeks") else None,
    )
    out = {}
    for v in job.get("outs", OUTS):
        a = np.asarray(sim.calculate(v, year), dtype=float)
        out[v] = [round(float(x), 2) for x in a]
    import policyengine_uk

    out["where"] = policyengine_uk.__file__
    return out


def trees():
    """main and the trial repair, once for all workers."""
    done = WORK / "done"
    try:
        WORK.mkdir()
    except FileExistsError:
        for _ in range(600):
            if done.exists():
                return
            time.sleep(1)
        raise TimeoutError("trees")
    run = lambda *a, **k: subprocess.run(a, check=True, cwd=ROOT, **k)
    run("git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk", MAIN)
    (WORK / "main").mkdir()
    tar = subprocess.Popen(["git", "archive", MAIN, "policyengine_uk", "pyproject.toml"], cwd=ROOT, stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(WORK / "main")], stdin=tar.stdout, check=True)
    shutil.copytree(ROOT / "policyengine_uk", WORK / "was" / "policyengine_uk")
    run("git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk", BEFORE)
    q = "variables/gov/dfe/extended_childcare_entitlement/extended_childcare_entitlement_qualifying_child.py"
    for name in ("policyengine_uk/" + q, "policyengine_uk/utils/childcare.py"):
        text = subprocess.run(["git", "show", f"{BEFORE}:{name}"], cwd=ROOT, capture_output=True, check=True).stdout
        (WORK / "was" / name).write_bytes(text)
    done.write_text("ok")


def three_ways(jobs, versions=("main", "head", "was")):
    trees()
    folder = Path(tempfile.mkdtemp())
    (folder / "jobs.json").write_text(json.dumps(jobs))
    shutil.copy(__file__, folder / "worker.py")
    result = {}
    for v in versions:
        path = str(ROOT if v == "head" else WORK / v)
        r = subprocess.run(
            [sys.executable, str(folder / "worker.py"), str(folder / "jobs.json"), str(folder / v)],
            env=dict(os.environ, PYTHONPATH=path), cwd=folder, capture_output=True, text=True,
        )
        assert r.returncode == 0, v + r.stderr[-3000:]
        result[v] = json.loads((folder / v).read_text())
        assert all(x["where"].startswith(path) for x in result[v]), result[v][0]["where"]
    return result


def fail(lines):
    import pytest

    import base64
    import zlib

    name = os.environ["PYTEST_CURRENT_TEST"].split("::")[1].split(" ")[0]
    data = base64.b64encode(zlib.compress("\n".join(lines).encode(), 9)).decode()
    pytest.fail("\n".join(f"Z|{name}|{i:03}|{data[i * 300 : i * 300 + 300]}" for i in range(len(data) // 300 + 1)), pytrace=False)


def adult(pay=0, **facts):
    return {"age": 35, "employment_income": pay, "is_parent": True, **facts}


def carer(pay=0, **facts):
    return adult(pay, is_foster_parent=True, **facts)


def kid(year, kind, **facts):
    back, day = {"3": (3, 115), "2": (2, 115), "1": (1, 615), "0": (1, 1115), "4": (4, 1115), "5": (4, 601), "t": (3, 920), "g": (16, 115)}[kind]
    born = (year - back) * 10000 + day
    age = year - born // 10000 - (born % 10000 > 1006)
    return {"age": max(age, 0), "date_of_birth": born, **facts}


def foster(year, kind, agreed=True):
    return kid(year, kind, **{LA: True, AGREED: agreed})


# ---------------------------------------------------------------- the draw
MINIMUM = {2017: 7.50, 2018: 7.83, 2019: 8.21, 2020: 8.72, 2021: 8.91, 2022: 9.50, 2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}


OMIT = False


def draw_adult(rng, fosters):
    t = {"fosters": fosters, "kind": rng.choice(["job"] * 5 + ["trade", "loss", "oldloss", "ended", "ended", "voluntary", "none", "none"])}
    t["pay"], t["parts"], t["income"] = 0, {}, None
    if t["kind"] in ("job", "trade", "ended"):
        t["pay"] = rng.choice([100, 100_000, 900_000, 1_800_000, 3_000_000, 3_000_000, 6_000_000, 9_900_000, 13_500_054, 14_000_000])
    t["interest"] = rng.choice([0, 0, 0, 12_345, 900_000])
    t["profit"] = rng.choice([0, 0, 0, 100_000, 2_500_000]) if fosters and t["pay"] < 6_000_000 else 0
    if t["kind"] in ("job", "ended") and rng.random() < 0.25:
        # Whole pence from many parts that add up to about 100,000 pounds.
        t["profit"], t["interest"] = 0, 0
        total = rng.choice([9_999_900, 9_999_999, 10_000_000, 10_000_000, 10_000_000, 10_000_001, 10_000_100])
        plus = {k: rng.randint(1, top) for k, top in PLUS if rng.random() < 0.5}
        minus = {k: rng.randint(1, top) for k, top in MINUS if rng.random() < 0.5}
        gift = rng.choice([0, 0, rng.randint(1, 2_000), rng.randint(20_000, 400_000)]) * 100
        if rng.random() < 0.3:
            minus["personal_pension_contributions"] = rng.randint(3_500_000, 5_500_000)
        t["pay"] = total - sum(plus.values()) + sum(minus.values()) + gift
        t["parts"] = {k: v / 100 for k, v in {**plus, **minus}.items()}
        if gift:
            t["parts"]["gift_aid"] = gift * 8 // 10 / 100
        t["income"] = total
    t["unable"] = rng.random() < 0.15
    t["leave"] = t["kind"] == "job" and rng.random() < 0.12
    t["start"] = t["kind"] in ("trade", "loss") and rng.random() < 0.3
    t["said"] = rng.random() < 0.3
    t["age"] = rng.choice([26, 35, 35, 52, 66, 71])
    return t


PLUS = [("savings_interest_income", 900_000), ("property_income", 1_500_000), ("company_car_benefit", 900_000), ("private_pension_income", 1_500_000), ("statutory_sick_pay", 300_000), ("statutory_maternity_pay", 800_000)]
MINUS = [("employee_pension_contributions", 900_000), ("payroll_giving", 100_000)]


def facts_of(t):
    d = adult(t["pay"] / 100 if t["kind"] in ("job", "ended") else 0, **t["parts"])
    d["age"] = t["age"]
    if t["parts"]:
        d["uses_property_allowance"] = False
    if t["kind"] in ("loss", "oldloss"):
        d["trading_loss"] = 500
    trade = t["pay"] if t["kind"] == "trade" else 0
    if trade + t["profit"]:
        d["self_employment_income"] = (trade + t["profit"]) / 100
        d["uses_trading_allowance"] = False
    if t["interest"]:
        d["savings_interest_income"] = t["interest"] / 100
    if t["kind"] in ("job", "trade", "ended", "loss"):
        d["hours_worked"] = 1_600
    if t["kind"] == "voluntary":
        d["hours_worked"] = 150
    if t["fosters"]:
        d["is_foster_parent"] = True
    for k, v in (("unable", UNABLE), ("leave", LEAVE), ("start", START)):
        if t[k]:
            d[v] = True
    outside = t["kind"] in ("job", "trade", "loss")
    # What the input's text asks: no for ended, voluntary or only fostering.
    if t["kind"] in ("ended", "voluntary", "oldloss") or (t["fosters"] and not outside):
        d[ANSWER] = False
    elif t["said"]:
        d[ANSWER] = True
    return d


def draw_family(rng, year):
    fosters = rng.random() < 0.88
    n = rng.choice([1, 1, 2, 2, 2])
    truth = [draw_adult(rng, fosters)]
    if n == 2:
        truth.append(draw_adult(rng, fosters and rng.random() < 0.4))
    kids = []
    on_leave = any(t["leave"] for t in truth)
    for _ in range(rng.choice([1, 1, 2])):
        k = rng.choice("33333221104g")
        cause = on_leave and rng.random() < 0.4
        kids.append(("own", k, cause, False))
    for _ in range(rng.choice([1, 1, 2]) if fosters else rng.choice([0, 0, 1])):
        kids.append(("foster", rng.choice("333332211045t"), False, fosters and rng.random() < 0.85))
    return truth, kids


def persons(year, truth, kids):
    out = [facts_of(t) for t in truth]
    if OMIT:
        for d in out:
            d.pop(ANSWER, None)
    for who, k, cause, agreed in kids:
        d = foster(year, k, agreed) if who == "foster" else kid(year, k)
        if any(t["leave"] for t in truth):
            d[CAUSE] = cause
        out.append(d)
    return out


def due_terms(year, truth, who, cause, agreed, any_agreed):
    """SI 2016/1257 regs 4 to 9 (to November 2022), then SI 2022/1134 regs 14
    to 18: which of the three terms the family's work conditions allow."""
    minimum = MINIMUM.get(year, 13.0) * 16 * 52
    answer = []
    for term in range(3):
        old = year < 2022 or (year == 2022 and term < 2)
        gap = year == 2022 and term == 2
        if who == "foster" and (not agreed or year < 2018 or (year == 2018 and term == 0)):
            answer.append(False)
            continue
        if who == "own" and year < 2017:
            answer.append(True)
            continue

        def income_ok(t):
            return (t["income"] or t["pay"] + t["interest"] + t["profit"]) <= 10_000_000

        def works(t):
            outside = t["kind"] in ("job", "trade", "loss")
            earned = (t["pay"] if outside else 0) + t["profit"]
            enough = earned / 100 >= minimum
            leave = t["leave"] and not (cause and who == "own")
            if who == "foster":
                if t["fosters"]:
                    return outside and (not gap or enough or leave or t["start"])
                return (outside and enough) or leave or t["start"] if outside else False
            if t["fosters"] and not old and not gap:
                return True  # fostering is itself self-employment, no minimum
            return enough or leave or t["start"]

        m = [works(t) and income_ok(t) for t in truth]
        fine = []
        for i, t in enumerate(truth):
            other = len(truth) == 2 and m[1 - i]
            excuse = t["unable"] and other and (income_ok(t) if old else True)
            if gap and who == "foster" and not t["fosters"]:
                excuse = False
            fine.append(m[i] or excuse)
        answer.append(all(fine))
    return answer


def rates_and_hours(year, k):
    """(weekly working-parent hours, weekly free base hours, base kind) by term."""
    born_back, day = {"3": (3, 115), "2": (2, 115), "1": (1, 615), "0": (1, 1115), "4": (4, 1115), "5": (4, 601), "t": (3, 920), "g": (16, 115)}[k]
    born = (year - born_back, day // 100, day % 100)
    starts = [(year, 4, 1), (year, 9, 1), (year + 1, 1, 1)]
    out = []
    for t, s in enumerate(starts):
        def reached(y, m=0):
            mm = born[1] + m
            b = (born[0] + y + (mm - 1) // 12, (mm - 1) % 12 + 1, born[2])
            return b < s
        four = (born[0] + 4, born[1], born[2])
        school_from = (born[0] + 4 if (born[1], born[2]) < (9, 1) else born[0] + 5, 9, 1)
        if s >= school_from:
            out.append((0, 0, None))
            continue
        ym = (s[0], s[1])
        band = "3" if reached(3) else "2" if reached(2) else "b" if reached(0, 9) else None
        work = 0
        if band == "3":
            work = 30 if ym >= (2017, 9) else 0
        elif band == "2":
            work = 30 if ym >= (2025, 9) else 15 if ym >= (2024, 4) else 0
        elif band == "b":
            work = 30 if ym >= (2025, 9) else 15 if ym >= (2024, 9) else 0
        out.append((work, 15 if band in ("2", "3") else 0, band))
    return out


def draw_jobs(years, families):
    jobs, notes = [], []
    for year in years:
        rng = random.Random(f"closing-{OMIT}-{year}")
        homes, note = [], []
        while len(note) < families:
            fams = []
            for _ in range(2 if rng.random() < 0.2 else 1):
                truth, kids = draw_family(rng, year)
                fams.append(persons(year, truth, kids))
                note.append((len(homes), truth, kids))
            homes.append([rng.choice(ENGLAND) if rng.random() < 0.8 else rng.choice(OTHER), fams])
        # Funding rates: each age band from an ordinary earner's child.
        jobs.append({"year": year, "homes": homes, "outs": OUTS + HOME + SAME})
        notes.append(note)
    return jobs, notes


MOVES = {}


def draw_table(years, families=170):
    MOVES.clear()
    lines, tally, examples = [], collections.Counter(), {}
    big = collections.defaultdict(float)
    jobs, notes = draw_jobs(years, families)
    got = three_ways(jobs)
    from policyengine_uk.system import system

    for j, (job, note) in enumerate(zip(jobs, notes)):
        year = job["year"]
        scale = system.parameters(f"{year}-04-30").gov.dfe.childcare_funding_rate
        rate = {"b": scale.calc(1), "2": scale.calc(2), "3": scale.calc(3)}
        g = {v: got[v][j] for v in got}
        size_of = [sum(len(f) for f in h[1]) for h in job["homes"]]
        rows_of = [sum(size_of[:i]) for i in range(len(size_of))]
        for a, b in (("main", "head"), ("was", "head")):
            for name in OUTS + HOME + SAME:
                per_person = len(g[a][name]) == sum(size_of)
                for i, (x, y) in enumerate(zip(g[a][name], g[b][name])):
                    if abs(x - y) <= 0.05:
                        continue
                    kind = ""
                    if per_person:
                        h = max(q for q, r in enumerate(rows_of) if r <= i)
                        facts = [p for f in job["homes"][h][1] for p in f][i - rows_of[h]]
                        kind = " foster" if facts.get(LA) else " own"
                    up = "up" if y > x else "down"
                    MOVES.setdefault((a, name + kind, up), []).append((round(abs(x - y), 2), year))
        for name in SAME:
            if g["main"][name] != g["head"][name]:
                tally["changed outside childcare: " + name] += 1
        at = 0
        for (h, truth, kids) in note:
            region = job["homes"][h][0]
            england = region in ENGLAND
            size = len(truth) + len(kids)
            rows = range(at + len(truth), at + size)
            at += size
            any_agreed = any(k[3] for k in kids)
            tally["families"] += 1
            fam_worse = {}
            sums = collections.Counter()
            for (who, k, cause, agreed), r in zip(kids, rows):
                terms = rates_and_hours(year, k)
                ok = due_terms(year, truth, who, cause, agreed, any_agreed)
                gross = sum(w * 38 / 3 * rate[b] * o for (w, _, b), o in zip(terms, ok) if b) if england else 0
                # A looked-after two-year-old has the 15 targeted hours in law.
                base = sum(15 * 38 / 3 * rate[b] for (_, x, b) in terms if b == "3" and x) if england else 0
                law = gross
                two = sum(15 * 38 / 3 * rate[b] for (_, x, b) in terms if b == "2" and x) if england else 0
                val = {v: g[v][GROSS][r] for v in g}
                sums["law"] += law
                for v in val:
                    sums[v] += val[v]
                tally[who + " children"] += 1
                if abs(val["main"] - val["head"]) > 0.05:
                    tally[f"{who} moved by the change"] += 1
                for v in ("main", "head", "was"):
                    if abs(val[v] - law) > 0.1:
                        tally[f"{who} off the law on {v} ({'over' if val[v] > law else 'under'})"] += 1
                if abs(val["head"] - law) > 0.1:
                    examples.setdefault(f"head {who} {'over' if val['head'] > law else 'under'} (main differs from law by {'the same' if abs(val['main'] - val['head']) < 0.05 else 'more or less'})", []).append((year, k, val["main"], val["head"], round(law, 2), truth, agreed, cause))
                for v in ("head", "was"):
                    if abs(val[v] - law) > abs(val["main"] - law) + 0.05:
                        fam_worse[v] = True
                        key = f"{v} {who} FURTHER"
                        tally[key] += 1
                        big[key] = max(big[key], abs(val[v] - val["main"]))
                        examples.setdefault(key, []).append((year, k, val["main"], val[v], round(law, 2), truth, agreed, cause))
                    if abs(g[v][UNIVERSAL][r] - base) > 0.05 and abs(g["main"][UNIVERSAL][r] - base) <= 0.05:
                        tally[f"{v} {who} universal further"] += 1
                    if who == "foster" and abs(g[v][TARGET][r] - two) > 0.05 and abs(g["main"][TARGET][r] - two) <= 0.05:
                        tally[f"{v} foster targeted further"] += 1
                if who == "foster" and agreed and abs(g["head"][TARGET][r] - two) > 0.05:
                    tally["head agreed foster targeted off the law"] += 1
                funded = {v: g[v][TOP][r] + g[v][UNIVERSAL][r] + g[v][TARGET][r] for v in g}
                if who == "foster" and agreed:
                    want = max(law, 0) + sum(max(0, 15 * 38 / 3 * rate[b] - w * 38 / 3 * rate[b] * o) for (w, x, b), o in zip(terms, ok) if b and x) * (1 if england else 0)
                    if abs(funded["head"] - want) > 0.1 and abs(val["head"] - law) <= 0.1:
                        tally["head agreed foster total funded off the law"] += 1
                        examples.setdefault("funded", []).append((year, k, funded["main"], funded["head"], round(want, 2), truth, agreed, cause))
            for v in fam_worse:
                tally[f"{v} families further from the law"] += 1
            if abs(sums["head"] - sums["main"]) > 0.05:
                tally["families moved"] += 1
                if not england:
                    tally["moved outside England"] += 1
    for (a, name, up), xs in sorted(MOVES.items()):
        lines.append(f"MOVE from {a}: {name} {up} x{len(xs)} largest {max(xs)[0]} years {sorted({y for _, y in xs})}")
    lines.append(f"years {years} homes " + str(sum(len(j["homes"]) for j in jobs)))
    lines += [f"{k}: {v}" + (f" largest {big[k]:.2f}" if k in big else "") for k, v in sorted(tally.items())]
    for key, xs in sorted(examples.items()):
        groups = collections.Counter()
        first = {}
        for x in xs:
            sig = " + ".join(("F" if t["fosters"] else "") + t["kind"] + ("" if t["pay"] < 1_000_000 else ">min" if t["pay"] <= 9_000_000 else ">" + str(t["pay"] + t["interest"])) + (" fp" + str(t["profit"] // 100) if t["profit"] else "") + (f" total{t['income']}" if t["income"] else "") + "".join(" " + q for q in ("unable", "leave", "start") if t[q]) for t in x[5])
            groups[sig] += 1
            first.setdefault(sig, x[:5])
        lines.append("-- " + key)
        lines += [f"   x{n} {s}: {first[s]}" for s, n in groups.most_common(40)]
    return lines


def test_draw_a():
    fail(draw_table([2015, 2016, 2017, 2018]))


def test_draw_b():
    fail(draw_table([2019, 2020, 2021, 2022]))


def test_draw_c():
    fail(draw_table([2023, 2024, 2025, 2026]))


def test_draw_d():
    fail(draw_table([2027, 2028, 2029, 2030]))


def test_omitted():
    global OMIT
    OMIT = True
    try:
        fail(draw_table([2022, 2023, 2026, 2030]))
    finally:
        OMIT = False


if __name__ == "__main__":
    jobs = json.loads(Path(sys.argv[1]).read_text())
    Path(sys.argv[2]).write_text(json.dumps([compute(j) for j in jobs]))

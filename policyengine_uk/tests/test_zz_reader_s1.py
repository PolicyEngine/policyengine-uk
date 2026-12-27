"""Throwaway tables for a reading of #3611: not for merging. Fails on purpose.

Each table runs the same made-up homes on three versions: main 6c03859, the
change laid on it, and a trial repair."""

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
ROOT = Path(__file__).resolve().parents[2]
WORK = Path(tempfile.gettempdir()) / "zz-s1"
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
    shutil.copytree(ROOT / "policyengine_uk", WORK / "fix" / "policyengine_uk")
    fix = ROOT / "policyengine_uk/tests/zz_fix"
    q = "variables/gov/dfe/extended_childcare_entitlement/extended_childcare_entitlement_qualifying_child.py"
    shutil.copy(fix / "qualifying_child.txt", WORK / "fix/policyengine_uk" / q)
    shutil.copy(fix / "childcare.txt", WORK / "fix/policyengine_uk/utils/childcare.py")
    done.write_text("ok")


def three_ways(jobs, versions=("main", "head", "fix")):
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
    back, day = {"3": (3, 115), "2": (2, 115), "1": (1, 615), "0": (1, 1115), "4": (4, 1115), "5": (4, 601), "t": (3, 920)}[kind]
    born = (year - back) * 10000 + day
    age = year - born // 10000 - (born % 10000 > 1006)
    return {"age": max(age, 0), "date_of_birth": born, **facts}


def foster(year, kind, agreed=True):
    return kid(year, kind, **{LA: True, AGREED: agreed})


# ---------------------------------------------------------------- the limit
def penny_family(rng, total, big, who, mode):
    """Whole pence that add up to ``total`` for the adult ``who``."""
    year = 2026
    parts = {}
    extra = rng.choice([0, 1, 2, 3])
    if mode == "entered pay":
        parts["statutory_maternity_pay"] = rng.randint(1, 800_000)
    if mode == "calculated pay":
        weekly = rng.randint(200_00, 1900_00) // 10 * 10
        parts["zz"] = weekly
    parts["savings_interest_income"] = rng.randint(0, 900_000)
    if extra:
        parts["property_income"] = rng.randint(1, 2_000_000)
        parts["company_car_benefit"] = rng.randint(1, 900_000)
    if extra > 1:
        parts["private_pension_income"] = rng.randint(1, 1_500_000)
        parts["statutory_sick_pay"] = rng.randint(1, 300_000)
    minus = {}
    if extra == 3 or big:
        minus["employee_pension_contributions"] = rng.randint(1, 900_000)
        minus["gift"] = rng.randint(1, 800) * 100
        minus["payroll_giving"] = rng.randint(1, 100_000)
    if big:
        minus["personal_pension_contributions"] = rng.randint(4_000_000, 5_500_000)
    maternity = 0
    if "zz" in parts:
        weekly = parts.pop("zz")
        maternity = 6 * 9 * weekly // 10
        assert 6 * 9 * weekly % 10 == 0
    pay = total - sum(parts.values()) - maternity + sum(minus.values())
    facts = {k: v / 100 for k, v in {**parts, **minus}.items() if k != "gift"}
    if "gift" in minus:
        facts["gift_aid"] = minus["gift"] * 0.8 / 100
    if maternity:
        facts["raw_person_weight"] = weekly / 100
    facts["uses_property_allowance"] = False
    if mode == "entered totals":
        facts["statutory_maternity_pay"] = 4_000
        smp = rng.randint(1, 800_000)
        pay -= smp
        facts["employment_benefits"] = (smp + parts.get("statutory_sick_pay", 0)) / 100
        if rng.random() < 0.3:
            facts["adjusted_net_income"] = total / 100
    person = (carer if who == 0 else adult)(pay / 100, **facts)
    adults = [person] if who == 0 and rng.random() < 0.5 else [person, adult(30_000)] if who == 0 else [carer(30_000), person]
    return pay, adults + [foster(year, "3"), kid(year, "3")]


MODES = ["entered pay", "calculated pay", "entered totals"]


def limit_table(part):
    lines = []
    for mode in MODES:
        for big in (False, True):
            rng = random.Random(f"s1-{part}-{mode}-{big}")
            for who in (0, 1):
                homes, totals, pays = [], [], []
                for _ in range(200):
                    for total in (9_999_999, 10_000_000, 10_000_001):
                        pay, family = penny_family(rng, total, big, who, mode)
                        homes.append(["LONDON", [family]])
                        totals.append(total)
                        pays.append(pay)
                job = {"year": 2026, "homes": homes, "weeks": mode == "calculated pay", "outs": [TOP]}
                got = three_ways([job])
                sizes = [len(h[1][0]) for h in homes]
                count = {v: collections.Counter() for v in got}
                worse = collections.Counter()
                example = ""
                at = 0
                for s, t, p, h in zip(sizes, totals, pays, homes):
                    due = t <= 10_000_000
                    r = {v: got[v][0][TOP][at + s - 2 : at + s] for v in got}
                    at += s
                    for v in r:
                        count[v][t, "f"] += r[v][0] > 0
                        count[v][t, "o"] += r[v][1] > 0
                    for v in ("head", "fix"):
                        for i, c in enumerate("fo"):
                            if (r[v][i] > 0) != due and (r["main"][i] > 0) == due:
                                worse[v, c, t - 10_000_000] += 1
                                if v == "head" and not example:
                                    example = f"{c} {t} " + json.dumps({k: x for k, x in h[1][0][who].items() if k not in ("age", "is_parent")})
                lines.append(
                    f"{mode}|{'big' if big else 'small'}|adult{who + 1}: "
                    + " ; ".join(f"{v} " + " ".join(f"{c}:" + "/".join(str(count[v][t, c]) for t in (9_999_999, 10_000_000, 10_000_001)) for c in "fo") for v in got)
                    + f" ; worse {dict(worse)}"
                )
                if example:
                    lines.append("   " + example)
    return lines


def test_limit_0():
    fail(limit_table(0))


def test_limit_1():
    fail(limit_table(1))


# ---------------------------------------------------------------- named homes
def named(year):
    f3, o3 = foster(year, "3"), kid(year, "3")
    f1 = foster(year, "1")
    no = {ANSWER: False}
    hours = {"hours_worked": 100}
    se = lambda x: {"self_employment_income": x}
    return [
        ("the home of the repair", [carer(96_658.41, savings_interest_income=100.16, statutory_maternity_pay=3_241.44), f3, o3]),
        ("same, a penny less", [carer(96_658.40, savings_interest_income=100.16, statutory_maternity_pay=3_241.44), f3, o3]),
        ("150,000.01 less 50,000.01", [carer(150_000.01, employment_expenses=50_000.01), f3, o3]),
        ("150,000.01 less 50,000.02", [carer(150_000.01, employment_expenses=50_000.02), f3, o3]),
        ("135,000.54 less pension 35,000.54", [carer(135_000.54, personal_pension_contributions=35_000.54), f3, o3]),
        ("270,000 less gift 136,000", [carer(270_000, gift_aid=136_000), f3, o3]),
        ("lone, ended job 30,000, no", [carer(30_000, **no), f3, o3]),
        ("lone, ended job 30,000, omitted", [carer(30_000), f3, o3]),
        ("ended 30,000 no + partner 30,000", [carer(30_000, **no), adult(30_000), f3, o3]),
        ("ended 30,000 no + partner 30,000 baby", [carer(30_000, **no), adult(30_000), f1, kid(year, "1")]),
        ("ended 30,000 no, start-up", [carer(30_000, **no, **{START: True}), f3, o3]),
        ("ended 1,000 no", [carer(1_000, **no), f3, o3]),
        ("ended 30,000 no, leave", [carer(30_000, **no, **{LEAVE: True}), f3, o3]),
        ("ended 30,000 no + unable partner", [carer(30_000, **no), adult(0, **{UNABLE: True}), f3, o3]),
        ("partner ended 30,000 no", [carer(30_000), adult(30_000, **no), f3, o3]),
        ("partner ended 30,000 omitted", [carer(30_000), adult(30_000), f3, o3]),
        ("voluntary hours, omitted", [carer(0, **hours), f3, o3]),
        ("voluntary hours, yes", [carer(0, **hours, **{ANSWER: True}), f3, o3]),
        ("voluntary hours, no", [carer(0, **hours, **no), f3, o3]),
        ("voluntary two babies, omitted", [carer(0, **hours), f1, f1]),
        ("voluntary + partner 30,000, omitted", [carer(0, **hours), adult(30_000), f3, o3]),
        ("loss 500 with hours", [carer(0, trading_loss=500, **hours), f3, o3]),
        ("loss 500 alone", [carer(0, trading_loss=500), f3, o3]),
        ("pay 1", [carer(1), f3, o3]),
        ("fostering 25,000, omitted", [carer(0, **se(25_000)), f3, o3]),
        ("fostering 25,000, no", [carer(0, **se(25_000), **no), f3, o3]),
        ("fostering 25,000 no + partner 30,000", [carer(0, **se(25_000), **no), adult(30_000), f3, o3]),
        ("fostering 1,000, no", [carer(0, **se(1_000), **no), f3, o3]),
        ("fostering 0, no", [carer(0, **no), f3, o3]),
        ("two carers ended 30,000 no + job", [carer(30_000, **no), carer(30_000), f3, o3]),
        ("no agreed child, 1,000", [carer(1_000), foster(year, "3", False), o3]),
    ]


def test_named():
    lines, table = [], {}
    years = (2019, 2022, 2023, 2026, 2031)
    jobs = [{"year": y, "homes": [["LONDON", [f]] for _, f in named(y)], "outs": [TOP]} for y in years]
    got = three_ways(jobs)
    for j, y in enumerate(years):
        at = 0
        for name, family in named(y):
            n = len(family)
            r = {v: got[v][j][TOP][at + n - 2 : at + n] for v in got}
            at += n
            table.setdefault(name, []).append(f"{y} " + " ".join(f"{v[0]}:{r[v][0]:.2f},{r[v][1]:.2f}" for v in r))
    fail([f"{n} => " + " | ".join(v) for n, v in table.items()])


# ---------------------------------------------------------------- the draw
MINIMUM = {2017: 7.50, 2018: 7.83, 2019: 8.21, 2020: 8.72, 2021: 8.91, 2022: 9.50, 2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}


def draw_adult(rng, fosters):
    t = {"fosters": fosters, "kind": rng.choice(["job"] * 5 + ["trade", "ended", "voluntary", "none", "none"])}
    t["pay"] = 0
    if t["kind"] in ("job", "trade", "ended"):
        t["pay"] = rng.choice([100, 100_000, 500_000, 2_500_000, 3_000_000, 3_000_000, 6_000_000, 9_900_000, 13_500_054, 14_000_000])
    t["interest"] = rng.choice([0, 0, 0, 12_345])
    if t["kind"] == "job" and rng.random() < 0.18:
        t["interest"] = rng.randint(1, 900_000)
        t["pay"] = rng.choice([9_999_999, 10_000_000, 10_000_000, 10_000_001]) - t["interest"]
    t["profit"] = rng.choice([0, 0, 0, 100_000, 2_500_000]) if fosters and t["pay"] < 9_000_000 else 0
    t["unable"] = rng.random() < 0.15
    t["leave"] = t["kind"] == "job" and rng.random() < 0.12
    t["start"] = t["kind"] == "trade" and rng.random() < 0.4
    t["said"] = rng.random() < 0.3
    return t


def facts_of(t):
    d = adult(t["pay"] / 100 if t["kind"] in ("job", "ended") else 0)
    trade = t["pay"] if t["kind"] == "trade" else 0
    if trade + t["profit"]:
        d["self_employment_income"] = (trade + t["profit"]) / 100
        d["uses_trading_allowance"] = False
    if t["interest"]:
        d["savings_interest_income"] = t["interest"] / 100
    if t["kind"] in ("job", "trade", "ended"):
        d["hours_worked"] = 1_600
    if t["kind"] == "voluntary":
        d["hours_worked"] = 150
    if t["fosters"]:
        d["is_foster_parent"] = True
    for k, v in (("unable", UNABLE), ("leave", LEAVE), ("start", START)):
        if t[k]:
            d[v] = True
    outside = t["kind"] in ("job", "trade")
    # What the input's text asks: no for ended, voluntary or only fostering.
    if t["kind"] in ("ended", "voluntary") or (t["fosters"] and not outside):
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
        k = rng.choice("33333221104")
        cause = on_leave and rng.random() < 0.4
        kids.append(("own", k, cause, False))
    for _ in range(rng.choice([1, 1, 2]) if fosters else rng.choice([0, 0, 1])):
        kids.append(("foster", rng.choice("333332211045t"), False, fosters and rng.random() < 0.85))
    return truth, kids


def persons(year, truth, kids):
    out = [facts_of(t) for t in truth]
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

        def income_ok(t):
            return t["pay"] + t["interest"] + t["profit"] <= 10_000_000

        def works(t):
            outside = t["kind"] in ("job", "trade")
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
    born_back, day = {"3": (3, 115), "2": (2, 115), "1": (1, 615), "0": (1, 1115), "4": (4, 1115), "5": (4, 601), "t": (3, 920)}[k]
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
        rng = random.Random(f"s1-draw-{year}")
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


def draw_table(years, families=125):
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
        for name in SAME:
            if g["main"][name] != g["head"][name]:
                tally["changed outside childcare: " + name] += 1
        at, seen = 0, 0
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
                for v in ("main", "head", "fix"):
                    if abs(val[v] - law) > 0.1:
                        tally[f"{who} off the law on {v} ({'over' if val[v] > law else 'under'})"] += 1
                for v in ("head", "fix"):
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
    lines.append(f"years {years} homes " + str(sum(len(j["homes"]) for j in jobs)))
    lines += [f"{k}: {v}" + (f" largest {big[k]:.2f}" if k in big else "") for k, v in sorted(tally.items())]
    for key, xs in sorted(examples.items()):
        groups = collections.Counter()
        first = {}
        for x in xs:
            sig = " + ".join(("F" if t["fosters"] else "") + t["kind"] + ("" if t["pay"] < 1_000_000 else ">min" if t["pay"] <= 9_000_000 else ">" + str(t["pay"] + t["interest"])) + (" fp" + str(t["profit"] // 100) if t["profit"] else "") + "".join(" " + q for q in ("unable", "leave", "start") if t[q]) for t in x[5])
            groups[sig] += 1
            first.setdefault(sig, x[:5])
        lines.append("-- " + key)
        lines += [f"   x{n} {s}: {first[s]}" for s, n in groups.most_common(9)]
    return lines


def test_draw_a():
    fail(draw_table([2017, 2018, 2019, 2020, 2021]))


def test_draw_b():
    fail(draw_table([2022, 2023, 2024, 2025]))


def test_draw_c():
    fail(draw_table([2026, 2027, 2028, 2029, 2030]))


# ------------------------------------------------- homes without the new facts
def test_default():
    lines = []
    for block in (range(2015, 2023), range(2023, 2032)):
        jobs = []
        for year in block:
            rng = random.Random(f"s1-default-{year}")
            homes = []
            for _ in range(60):
                fams = []
                for _ in range(rng.choice([1, 1, 2])):
                    fam = []
                    for _ in range(rng.choice([1, 2])):
                        a = adult(rng.choice([0, 0, 1_000, 9_000, 15_000, 30_000, 60_000, 99_999.99, 100_000, 100_000.01, 130_000]))
                        a.update(
                            age=rng.choice([19, 24, 35, 50, 68]),
                            self_employment_income=rng.choice([0, 0, 0, -500, 1_000, 25_000]),
                            hours_worked=rng.choice([0, 0, 300, 1_800]),
                        )
                        for k, q in ((LEAVE, 0.1), (START, 0.1), (UNABLE, 0.15), ("receives_carers_allowance", 0.1)):
                            if rng.random() < q:
                                a[k] = True
                        fam.append(a)
                    for _ in range(rng.choice([0, 1, 1, 2, 3])):
                        fam.append(kid(year, rng.choice("321045t"), **({LA: True} if rng.random() < 0.15 else {})))
                    fams.append(fam)
                homes.append([rng.choice(ENGLAND + OTHER), fams])
            jobs.append({"year": year, "homes": homes, "outs": OUTS + HOME + SAME})
        got = three_ways(jobs, versions=("main", "head"))
        for j, job in enumerate(jobs):
            a, b = got["main"][j], got["head"][j]
            lines.append(f"{job['year']}: homes {len(job['homes'])} families {sum(len(h[1]) for h in job['homes'])} outputs that differ {[v for v in a if v != 'where' and a[v] != b[v]]} children with hours {sum(x > 0 for x in a[TOP])}")
    fail(lines)


def test_desc():
    f3, o3 = foster(2026, "3"), kid(2026, "3")
    plain = kid(2026, "1", **{LA: True})
    se, no = {"self_employment_income": 25_000}, {ANSWER: False}
    cost = {"childcare_expenses": 4_000}
    rows = [
        (2026, "carer 30,000, foster 3", [carer(30_000), f3]),
        (2026, "and a baby without, then with agreement", [carer(30_000), f3, plain]),
        (2026, "", [carer(30_000), f3, foster(2026, "1")]),
        (2026, "60,000, foster 2, own 2", [carer(60_000), foster(2026, "2"), kid(2026, "2")]),
        (2024, "60,000, foster 2", [carer(60_000), foster(2024, "2")]),
        (2026, "25,000 fostering no + 30,000", [carer(0, **se, **no), adult(30_000), f3, o3, kid(2026, "1")]),
        (2023, "the same", [carer(0, **se, **no), adult(30_000), foster(2023, "3"), kid(2023, "3")]),
        (2031, "the same", [carer(0, **se, **no), adult(30_000), foster(2031, "3"), kid(2031, "1")]),
        (2026, "1,000 with own 3", [carer(1_000), f3, o3]),
        (2019, "1,000 with own 3", [carer(1_000), foster(2019, "3"), kid(2019, "3")]),
        (2028, "100,000.01, foster 1 own 1", [carer(100_000.01), foster(2028, "1"), kid(2028, "1")]),
        (2031, "voluntary, two babies", [carer(0, hours_worked=100), foster(2031, "1"), foster(2031, "1")]),
        (2031, "fostering 25,000 omitted, baby", [carer(0, **se), foster(2031, "1")]),
        (2031, "ended job, two babies omitted", [carer(1_000), foster(2031, "1"), foster(2031, "1")]),
        (2026, "fostering 25,000 taxed", [carer(0, **se, **no), f3]),
        (2020, "110,000, foster 3", [carer(110_000), foster(2020, "3")]),
        (2031, "ordinary parent 100,000.01", [adult(100_000.01), kid(2031, "3")]),
        (2022, "ended job, own 3, no", [carer(30_000, **no), foster(2022, "3"), kid(2022, "3")]),
        (2026, "no agreement, low income, foster 2", [carer(5_000), foster(2026, "2", False)]),
        (2026, "no agreement, 60,000, foster 2", [carer(60_000), foster(2026, "2", False)]),
        (2031, "ended 30,000 omitted, foster baby and own baby", [carer(30_000), foster(2031, "1"), kid(2031, "1")]),
        (2031, "ended 30,000 omitted, two foster babies", [carer(30_000), foster(2031, "1"), foster(2031, "1")]),
        (2031, "fostering 25,000 omitted, two babies", [carer(0, **se), foster(2031, "1"), foster(2031, "1")]),
        (2031, "fostering 25,000 no, baby", [carer(0, **se, **no), foster(2031, "1")]),
        (2026, "fostering 25,000 omitted, foster 3", [carer(0, **se), f3]),
        (2026, "voluntary, foster 3 and own 3", [carer(0, hours_worked=100), f3, o3]),
        (2026, "270,000 less gift", [carer(270_000, gift_aid=136_000), f3, o3]),
        (2026, "repair home a penny over", [carer(96_658.41, savings_interest_income=100.16, statutory_maternity_pay=3_241.44), f3]),
        (2031, "carer 1,000, partner ended omitted, own baby", [carer(1_000), adult(30_000), foster(2031, "1"), kid(2031, "1")]),
        (2026, "fosters only nil, own 3", [carer(0, **no), f3, o3]),
        (2026, "ended 1,000 no, own 3", [carer(1_000, **no), f3, o3]),
        (2026, "ended 30,000 no, own baby", [carer(30_000, **no), adult(30_000), f3, kid(2026, "1")]),
    ]
    outs = OUTS + HOME + ["income_tax", "ni_class_4"]
    got = three_ways([{"year": y, "homes": [["LONDON", [f]]], "outs": outs} for y, _, f in rows])
    lines = []
    for j, (y, name, _) in enumerate(rows):
        lines.append(f"{y} {name}")
        for v in ("main", "head"):
            g = got[v][j]
            lines.append(f"   {v}: top {g[TOP]} target {g[TARGET]} universal {g[UNIVERSAL]} net {g['household_net_income']} spend {g['gov_spending']} tax {g['income_tax'][0]} c4 {g['ni_class_4'][0]}")
    fail(lines)


if __name__ == "__main__":
    jobs = json.loads(Path(sys.argv[1]).read_text())
    Path(sys.argv[2]).write_text(json.dumps([compute(j) for j in jobs]))

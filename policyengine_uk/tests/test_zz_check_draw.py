"""Throwaway tables of made-up homes, not for merging. They fail on purpose so that
the log shows them. Each home runs on main 6c03859, on the pull request at
477a362f and on the files under test."""

import base64
import collections
import datetime as dt
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
WAS = "477a362feee62bf52ab6915e896eff4a87323ead"
URL = "https://github.com/PolicyEngine/policyengine-uk"
ROOT = Path(__file__).resolve().parents[2]
WORK = Path(tempfile.gettempdir()) / "zz-check"
TOP = "extended_childcare_entitlement_per_child"
GROSS = "extended_childcare_entitlement_total_per_child"
TARGET = "targeted_childcare_entitlement"
UNIVERSAL = "universal_childcare_entitlement"
FAMILY = "extended_childcare_entitlement"
KIDS = [TOP, GROSS, TARGET, UNIVERSAL]
REST = [
    "household_net_income", "household_tax", "household_benefits", "gov_balance",
    "income_tax", "national_insurance", "universal_credit", "child_benefit",
    "tax_free_childcare", "pension_credit",
]
NO = "foster_parent_work_agreed_for_free_hours"
LOOKED = "is_looked_after_by_local_authority"
AGREED = "foster_child_work_agreed_for_free_hours"
LEAVE = "tax_free_childcare_qualifying_temporary_absence"
CAUSE = "is_child_parental_leave_is_for"
CARERS = "tax_free_childcare_on_carers_leave"
START = "tax_free_childcare_self_employment_start_up_period"
UNABLE = "uc_limited_capability_for_WRA"


def compute(job):
    import numpy as np

    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    year = job["year"]
    known = system.variables
    people, bens, homes = {}, {}, {}
    for h, (region, families, claims) in enumerate(job["homes"]):
        here = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for n, facts in zip(names, family):
                people[n] = {k: {year: v} for k, v in facts.items() if k in known}
            bens[f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in claims.items()}}
            here += names
        homes[f"h{h}"] = {"members": here, "region": {year: region}}
    sim = Simulation(situation={"people": people, "benunits": bens, "households": homes})
    out = {}
    for name in job["outs"]:
        out[name] = [round(float(x), 2) for x in np.asarray(sim.calculate(name, year), dtype=float)]
    import policyengine_uk

    out["where"] = policyengine_uk.__file__
    return out


def trees():
    done = WORK / "done"
    try:
        WORK.mkdir()
    except FileExistsError:
        for _ in range(900):
            if done.exists():
                return
            time.sleep(1)
        raise TimeoutError
    for name, commit in (("main", MAIN), ("was", WAS)):
        subprocess.run(["git", "fetch", "--quiet", "--depth", "1", URL, commit], check=True, cwd=ROOT)
        (WORK / name).mkdir()
        tar = subprocess.Popen(["git", "archive", commit, "policyengine_uk", "pyproject.toml"], cwd=ROOT, stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", str(WORK / name)], stdin=tar.stdout, check=True)
    # The pull request's own 17 files on main, not its whole older tree.
    changed = subprocess.run(["git", "diff", "--name-only", MAIN, WAS, "--", *FILES], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    shutil.copytree(WORK / "main", WORK / "laid")
    for f in changed:
        if (WORK / "was" / f).exists():
            (WORK / "laid" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(WORK / "was" / f, WORK / "laid" / f)
    shutil.rmtree(WORK / "was")
    (WORK / "laid").rename(WORK / "was")
    done.write_text("ok")


FILES = [
    "policyengine_uk/utils/childcare.py",
    "policyengine_uk/variables/gov/dfe",
    "policyengine_uk/variables/input",
    "policyengine_uk/parameters/gov/dfe/extended_childcare_entitlement",
]


def run(jobs, versions=("main", "was", "head")):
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
        assert all(x["where"].startswith(path) for x in result[v])
    return result


def show(lines):
    import pytest

    name = os.environ["PYTEST_CURRENT_TEST"].split("::")[1].split(" ")[0]
    data = base64.b64encode(zlib.compress("\n".join(lines).encode(), 9)).decode()
    pytest.fail("\n".join(f"Z|{name}|{i:03}|{data[i * 300 : i * 300 + 300]}" for i in range(len(data) // 300 + 1)), pytrace=False)


# ------------------------------------------------------------ one adult
PAID = {"job", "trade", "tradeloss", "newjob"}  # goes on, outside fostering
HOURLY = {2017: 750, 2018: 783, 2019: 821, 2020: 872, 2021: 891, 2022: 950, 2023: 1042, 2024: 1144, 2025: 1221, 2026: 1271}
SUMS = [9_999_800, 9_999_999, 10_000_000, 10_000_000, 10_000_001, 10_000_001, 10_000_200]


def one_adult(rng, fosters):
    """All money in whole pence."""
    a = {"fosters": fosters, "pay": 0, "ended_pay": 0, "profit": 0, "ended_profit": 0, "fostering": 0, "loss": 0, "more": {}, "less": {}, "gift": 0, "hours": 0, "given": None}
    a["kind"] = rng.choices(
        ["job", "trade", "tradeloss", "newjob", "endedjob", "endedtrade", "voluntary", "nothing", "fosterloss"],
        [30, 8, 6, 4, 20, 5, 10, 12, 3 if fosters else 0],
    )[0]
    level = rng.choice([1, 100, 52_037, 100_000, 412_345, 2_000_000, 3_000_000, 4_567_891, 8_000_000, 9_900_000, 13_107_300, 26_000_000])
    k = a["kind"]
    if k == "job":
        a["pay"] = level
    if k == "trade":
        a["profit"] = level
    if k == "tradeloss":
        a["loss"] = rng.choice([50_000, 123_456])
        a["pay"] = rng.choice([0, 0, 3_000_000])
    if k == "newjob":
        a["ended_pay"], a["profit"] = 1_500_000, rng.choice([200_000, 2_500_000])
    if k == "endedjob":
        a["ended_pay"] = level
    if k == "endedtrade":
        a["ended_profit"] = level
    if k == "fosterloss":
        a["loss"] = 40_000
    if k in PAID or k.startswith("ended"):
        a["hours"] = rng.choice([0, 200, 1_700]) if k != "tradeloss" else 900
    if k == "voluntary":
        a["hours"] = rng.choice([1, 100, 900])
    if fosters and k != "fosterloss" and rng.random() < 0.35:
        a["fostering"] = rng.choice([1, 50_000, 100_000, 2_500_000])
    if rng.random() < 0.3:
        a["more"]["savings_interest_income"] = rng.choice([1, 60_050, 1_234_567])
    if rng.random() < 0.1:
        a["more"]["dividend_income"] = rng.choice([90_000, 1_500_000])
    pot = "pay" if k == "job" else "ended_pay" if k == "endedjob" else "profit" if k == "trade" else None
    if pot and rng.random() < 0.35:
        # Many parts whose sum is near 100,000 pounds.
        total = rng.choice(SUMS)
        a["more"] = {}
        for name, top in (("savings_interest_income", 2_000_000), ("property_income", 1_500_000), ("dividend_income", 1_000_000), ("private_pension_income", 1_200_000), ("company_car_benefit", 700_000), ("statutory_sick_pay", 250_000)):
            if rng.random() < 0.4:
                a["more"][name] = rng.randint(1, top)
        if rng.random() < 0.5:
            a["less"]["personal_pension_contributions"] = rng.choice([rng.randint(1, 900_000), rng.randint(3_400_000, 5_000_000)])
        if rng.random() < 0.3 and pot != "profit":
            a["less"]["employee_pension_contributions"] = rng.randint(1, 900_000)
        big = rng.random() < 0.4
        a["gift"] = rng.choice([0, rng.randint(1, 30) * 10_000, rng.randint(1, 4_000) * 400]) if not big else rng.randint(14, 18) * 800_000
        # Gross gift: a net gift of G pounds is G x 1.25.
        a["fostering"] = 0
        a[pot] = total - sum(a["more"].values()) + sum(a["less"].values()) + a["gift"] * 5 // 4
        if rng.random() < 0.08:
            a["given"] = rng.choice([9_999_999, 10_000_000, 10_000_001])
    a["unable"] = rng.random() < 0.16
    a["leave"] = k == "job" and rng.random() < 0.15
    a["carers"] = k == "job" and rng.random() < 0.06
    a["start"] = k in ("trade", "tradeloss") and rng.random() < 0.3
    a["says"] = rng.random() < 0.4
    a["age"] = rng.choice([27, 34, 41, 58, 67])
    return a


def income(a):
    if a["given"] is not None:
        return a["given"]
    total = sum(a[k] for k in ("pay", "ended_pay", "profit", "ended_profit", "fostering")) + sum(a["more"].values())
    # Reliefs can't take income below nothing.
    return max(0, total - a["loss"]) - sum(a["less"].values()) - a["gift"] * 5 // 4


def facts(a, omit=False):
    d = {"age": a["age"], "is_parent": True, "is_foster_parent": a["fosters"]}
    d["employment_income"] = (a["pay"] + a["ended_pay"]) / 100
    trade = a["profit"] + a["ended_profit"] + a["fostering"]
    if trade:
        d["self_employment_income"] = trade / 100
    if a["loss"]:
        d["trading_loss"] = a["loss"] / 100
    if trade or a["loss"]:
        d["uses_trading_allowance"] = False
    if "property_income" in a["more"]:
        d["uses_property_allowance"] = False
    for k, v in {**a["more"], **a["less"]}.items():
        d[k] = v / 100
    if a["gift"]:
        d["gift_aid"] = a["gift"] / 100
    if a["given"] is not None:
        d["adjusted_net_income"] = a["given"] / 100
    if a["hours"]:
        d["hours_worked"] = a["hours"]
    for k, v in (("unable", UNABLE), ("leave", LEAVE), ("carers", CARERS), ("start", START)):
        if a[k]:
            d[v] = True
    if omit:
        return d
    # The input's text: no if the reported work is only fostering or voluntary
    # work, or the paid job ended before the declaration.
    if a["kind"] in ("endedjob", "endedtrade", "voluntary", "fosterloss") or (a["kind"] == "nothing" and a["fosters"]):
        d[NO] = False
    elif a["says"]:
        d[NO] = a["kind"] != "nothing"
    return d


def one_child(rng, year, foster):
    if rng.random() < 0.12 and not foster:
        born = dt.date(year - 16, 1, 15)
    elif rng.random() < 0.15:
        # On and beside the days that begin a term.
        y = year - rng.choice([1, 2, 3, 4])
        born = rng.choice([dt.date(y, 3, 31), dt.date(y, 4, 1), dt.date(y, 8, 31), dt.date(y, 9, 1), dt.date(y, 12, 31), dt.date(y, 1, 1)])
    else:
        born = dt.date(year - 4, 1, 2) + dt.timedelta(days=rng.randrange(1_500))
    return {"foster": foster, "born": born, "cause": False, "agreed": foster}


def one_family(rng, year):
    fosters = rng.random() < 0.9
    adults = [one_adult(rng, fosters)]
    if rng.random() < 0.6:
        adults.append(one_adult(rng, fosters and rng.random() < 0.45))
    kids = [one_child(rng, year, False) for _ in range(rng.choice([0, 1, 1, 1, 2]))]
    kids += [one_child(rng, year, True) for _ in range(rng.choice([1, 1, 2]) if fosters else rng.choice([0, 0, 0, 1]))]
    if not kids:
        kids = [one_child(rng, year, False)]
    for k in kids:
        if k["foster"]:
            k["agreed"] = fosters and rng.random() < 0.88
    if any(a["leave"] for a in adults):
        for k in kids:
            if not k["foster"] and k["born"].year >= year - 1:
                k["cause"] = rng.random() < 0.6
    return adults, kids


def child_facts(k, year, leave):
    b = k["born"]
    d = {"date_of_birth": b.year * 10_000 + b.month * 100 + b.day, "age": max(0, year - b.year - ((b.month, b.day) > (10, 6)))}
    if k["foster"]:
        d[LOOKED], d[AGREED] = True, k["agreed"]
    if leave:
        d[CAUSE] = k["cause"]
    return d


# --------------------------------------------------------------- the law
def birthday(b, years, months=0):
    m = b.month - 1 + months
    return dt.date(b.year + years + m // 12, m % 12 + 1, min(b.day, [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m % 12]))


def weekly(b, start):
    """(working-parent hours, base hours, funding band) a week in the term that
    starts on ``start``: SI 2016/1257, SI 2022/1134 and SI 2014/2147."""
    fourth = birthday(b, 4)
    if start >= dt.date(fourth.year + (fourth >= dt.date(fourth.year, 9, 1)), 9, 1):
        return 0, 0, None
    if birthday(b, 3) < start:
        return (30 if start >= dt.date(2017, 9, 1) else 0), 15, "3"
    if birthday(b, 2) < start:
        return (30 if start >= dt.date(2025, 9, 1) else 15 if start >= dt.date(2024, 4, 1) else 0), 15, "2"
    if birthday(b, 0, 9) < start:
        return (30 if start >= dt.date(2025, 9, 1) else 15 if start >= dt.date(2024, 9, 1) else 0), 0, "1"
    return 0, 0, None


def qualifies(adults, kid, start, year, identified):
    """Whether every adult meets the conditions for this child in this term."""
    first = start < dt.date(2022, 12, 1)
    gap = start == dt.date(2023, 1, 1)
    if kid["foster"] and (not kid["agreed"] or start < dt.date(2018, 8, 31)):
        return False
    minimum = HOURLY.get(year, 1_300) * 16 * 52

    def in_limit(a):
        return income(a) <= 10_000_000

    def works(a):
        going_on = a["kind"] in PAID
        paid = a["kind"] in ("job", "trade", "newjob") or a["kind"] == "tradeloss"
        expected = a["pay"] + a["profit"]
        away = a["leave"] and not (kid["cause"] and not kid["foster"])
        away = away or (a["carers"] and start >= dt.date(2024, 4, 6)) or (a["carers"] and start == dt.date(2024, 4, 1) and year >= 2024)
        if kid["foster"]:
            if not going_on:
                return False
            if a["fosters"] and not gap:
                return paid
            return expected + 0 >= minimum or away or a["start"]
        if a["fosters"] and not first and not gap:
            return True  # regs 17(3)(a) and 16(3)(a)(i)
        return expected + a["fostering"] >= minimum or away or a["start"]

    ok = [works(a) and in_limit(a) for a in adults]
    if all(ok):
        return True
    if len(adults) == 1:
        return False
    for i, a in enumerate(adults):
        if ok[i]:
            continue
        if not (a["unable"] and ok[1 - i]):
            return False
        if first and not in_limit(a):
            return False
        if gap and kid["foster"] and not a["fosters"]:
            return False
    return True


def kind_of(a):
    s = ("F" if a["fosters"] else "") + a["kind"]
    money = a["pay"] + a["profit"] + a["ended_pay"] + a["ended_profit"]
    s += "" if money == 0 else "<min" if money < 800_000 else ">min"
    if a["fostering"]:
        s += "+fostering" + ("<min" if a["fostering"] < 800_000 else ">min")
    x = income(a)
    if abs(x - 10_000_000) <= 1:
        s += f"@{x}"
    if x > 10_000_001:
        s += "@over"
    if max([money, a["gift"] * 5 // 4]) > 13_107_200:
        s += " large"
    for k in ("unable", "leave", "carers", "start"):
        s += " " + k if a[k] else ""
    return s + (" given" if a["given"] is not None else "")


ENGLAND = ["LONDON", "NORTH_WEST", "SOUTH_WEST", "WEST_MIDLANDS", "YORKSHIRE"]
ELSEWHERE = ["WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def draw(years, families, omit=False, seed="check"):
    jobs, notes = [], []
    for year in years:
        rng = random.Random(f"{seed}-{year}-{omit}")
        homes, note = [], []
        while len(note) < families:
            here = []
            for _ in range(rng.choice([1, 1, 1, 1, 2])):
                adults, kids = one_family(rng, year)
                leave = any(a["leave"] for a in adults)
                here.append([facts(a, omit) for a in adults] + [child_facts(k, year, leave) for k in kids])
                note.append((len(homes), adults, kids))
            homes.append([rng.choice(ENGLAND) if rng.random() < 0.85 else rng.choice(ELSEWHERE), here, {}])
        jobs.append({"year": year, "homes": homes, "outs": KIDS + REST})
        notes.append(note)
    return jobs, notes


def table(years, families, omit=False, seed="check"):
    from policyengine_uk.system import system

    jobs, notes = draw(years, families, omit, seed)
    got = run(jobs)
    count, kinds, first, most = collections.Counter(), collections.defaultdict(collections.Counter), {}, collections.defaultdict(float)
    for j, (job, note) in enumerate(zip(jobs, notes)):
        year = job["year"]
        scale = system.parameters(f"{year}-04-30").gov.dfe.childcare_funding_rate
        rate = {b: float(scale.calc(a)) for b, a in (("1", 1), ("2", 2), ("3", 3))}
        g = {v: got[v][j] for v in got}
        for name in REST:
            for x, y in zip(g["main"][name], g["head"][name]):
                if abs(x - y) > 0.05:
                    count[f"moves {name} {'up' if y > x else 'down'}"] += 1
        at = 0
        for h, adults, kids in note:
            region = job["homes"][h][0]
            count["families"] += 1
            count["adults " + str(len(adults))] += 1
            here = " | ".join(kind_of(a) for a in adults)
            worse, before = set(), set()
            for c, kid in enumerate(kids):
                row = at + len(adults) + c
                who = "foster" if kid["foster"] else "own"
                gross = base = top = 0.0
                for start in (dt.date(year, 4, 1), dt.date(year, 9, 1), dt.date(year + 1, 1, 1)):
                    w, b, band = weekly(kid["born"], start)
                    if band is None or region not in ENGLAND:
                        continue
                    due = qualifies(adults, kid, start, year, any(k["agreed"] for k in kids))
                    value = 38 / 3 * rate[band]
                    gross += w * value * due
                    free = b if band == "3" or (kid["foster"] and kid["agreed"]) else 0
                    base += free * value
                    top += max(0, w * due - free) * value
                count[who + " children"] += 1
                seen = {v: g[v][GROSS][row] for v in g}
                money = {v: g[v][TOP][row] + g[v][UNIVERSAL][row] + g[v][TARGET][row] for v in g}
                sample = (year, str(kid["born"]), seen, round(gross, 2), {v: round(m, 2) for v, m in money.items()}, round(base + top, 2), [facts(a, omit) for a in adults], kid["agreed"], kid["cause"])
                for v in ("main", "was", "head"):
                    if abs(seen[v] - gross) > 0.1:
                        count[f"{v} {who} {'over' if seen[v] > gross else 'under'} the law"] += 1
                if abs(seen["head"] - seen["main"]) > 0.05:
                    count[f"moved {who} {'up' if seen['head'] > seen['main'] else 'down'}"] += 1
                    if region not in ENGLAND:
                        count["moved outside England"] += 1
                for v in ("was", "head"):
                    far = abs(seen[v] - gross) > abs(seen["main"] - gross) + 0.05
                    if kid["foster"]:
                        far = far or abs(money[v] - base - top) > abs(money["main"] - base - top) + 0.05
                    if far:
                        (worse if v == "head" else before).add(who)
                        key = f"{v} {who} FURTHER"
                        kinds[key][here] += 1
                        first.setdefault((key, here), sample)
                        most[key] = max(most[key], abs(seen[v] - seen["main"]))
                if abs(seen["head"] - gross) > 0.1:
                    key = f"head {who} {'over' if seen['head'] > gross else 'under'}, {'as main' if abs(seen['head'] - seen['main']) < 0.05 else 'moved'}"
                    kinds[key][here] += 1
                    first.setdefault((key, here), sample)
                if who == "foster" and kid["agreed"] and abs(seen["head"] - gross) <= 0.1 and abs(money["head"] - base - top) > 0.1:
                    kinds["head agreed foster money off"][here] += 1
                    first.setdefault(("head agreed foster money off", here), sample)
            count["head families FURTHER"] += bool(worse)
            count["was families FURTHER"] += bool(before)
            at += len(adults) + len(kids)
    lines = [f"years {years} homes {sum(len(j['homes']) for j in jobs)} omit {omit}"]
    lines += [f"{k}: {v}" for k, v in sorted(count.items())] + [f"largest {k}: {v:.2f}" for k, v in most.items()]
    for key, c in sorted(kinds.items()):
        lines.append(f"-- {key}: {sum(c.values())} children, {len(c)} kinds")
        for n, (here, times) in enumerate(c.most_common(400 if "FURTHER" in key else 45)):
            lines.append(f"   x{times} {here}" + (f" :: {first[key, here]}" if n < 14 else ""))
    return lines


def test_draw_1():
    show(table([2017, 2018, 2019, 2020], 165))


def test_draw_2():
    show(table([2021, 2022, 2023, 2024], 165))


def test_draw_3():
    show(table([2025, 2026, 2027], 220))


def test_draw_4():
    show(table([2028, 2029, 2030], 220))


def test_omit():
    show(table([2019, 2023, 2026, 2030], 170, omit=True))


# -------------------------------------------------- homes without fostering
def test_plain():
    """Every new input left out: main and the change have to agree."""
    jobs, rows = [], 0
    for year in range(2015, 2032):
        rng = random.Random(f"plain-{year}")
        homes = []
        for _ in range(36):
            here = []
            for _ in range(rng.choice([1, 1, 2])):
                adults, kids = one_family(rng, year)
                leave = any(a["leave"] for a in adults)
                family = [facts(a, True) for a in adults] + [child_facts(k, year, leave) for k in kids]
                for d in family:
                    d.pop("is_foster_parent", None)
                    d.pop(AGREED, None)
                here.append(family)
            claims = {k: rng.random() < 0.6 for k in ("would_claim_universal_childcare", "would_claim_targeted_childcare", "would_claim_extended_childcare")} if rng.random() < 0.5 else {}
            homes.append([rng.choice(ENGLAND + ELSEWHERE), here, claims])
        rows += len(homes)
        jobs.append({"year": year, "homes": homes, "outs": KIDS + REST})
    got = run(jobs, ("main", "head"))
    lines = [f"homes {rows}, results {len(KIDS + REST)}"]
    for j, job in enumerate(jobs):
        for name in job["outs"]:
            n = sum(abs(x - y) > 0.005 for x, y in zip(got["main"][j][name], got["head"][j][name]))
            if n:
                lines.append(f"DIFFERS {job['year']} {name} {n}")
    show(lines + ["done"])


# -------------------------------------------------- the description's homes
def person(pay=0, **more):
    return {"age": 35, "is_parent": True, "employment_income": pay, **more}


def fosterer(pay=0, **more):
    return person(pay, is_foster_parent=True, **more)


def born(year, day, **more):
    y, md = day // 10_000, day % 10_000
    return {"date_of_birth": day, "age": max(0, year - y - (md > 1006)), **more}


def placed(year, day, agreed=True):
    return born(year, day, **{LOOKED: True, AGREED: agreed})


SAID_NO = {NO: False}


def named():
    three, baby = 20230115, 20250615
    f3, o3, fb, ob = placed(2026, three), born(2026, three), placed(2026, baby), born(2026, baby)
    p30 = person(30_000)
    b31, o31 = placed(2031, 20300615), born(2031, 20300615)
    n23, a23 = born(2023, 20200115), placed(2023, 20200115)
    big = lambda pay: fosterer(pay, gift_aid=136_000)
    rows = [
        ("worked example", 2026, [[fosterer(30_000), f3, fb, placed(2026, baby, False)]]),
        ("two-year-olds 60,000", 2026, [[fosterer(60_000), placed(2026, 20240115), born(2026, 20240115)]]),
        ("two-year-old 2024", 2024, [[fosterer(60_000), placed(2024, 20220115)]]),
        ("fosters only 25,000, partner 30,000", 2026, [[fosterer(0, self_employment_income=25_000, **SAID_NO), p30, f3, o3, ob]]),
        ("the same 2023", 2023, [[fosterer(0, self_employment_income=25_000, **SAID_NO), p30, a23, n23]]),
        ("the same 2031 baby", 2031, [[fosterer(0, self_employment_income=25_000, **SAID_NO), p30, b31, o31]]),
        ("ended 2023", 2023, [[fosterer(30_000, **SAID_NO), a23, n23]]),
        ("ended 2026", 2026, [[fosterer(30_000, **SAID_NO), f3, o3]]),
        ("ended 2026 yes", 2026, [[fosterer(30_000, **{NO: True}), f3, o3]]),
        ("ended 2026 baby, partner 30,000", 2026, [[fosterer(30_000, **SAID_NO), p30, f3, ob]]),
        ("voluntary", 2026, [[fosterer(0, hours_worked=100), f3, o3]]),
        ("voluntary babies 2031", 2031, [[fosterer(0, hours_worked=100), b31, b31]]),
        ("penny over", 2026, [[fosterer(96_658.41, savings_interest_income=100.16, statutory_maternity_pay=3_241.44), f3, o3]]),
        ("penny at", 2026, [[fosterer(96_658.40, savings_interest_income=100.16, statutory_maternity_pay=3_241.44), f3, o3]]),
        ("270,000", 2026, [[big(270_000), f3, o3]]),
        ("269,999", 2026, [[big(269_999), f3, o3]]),
        ("270,001", 2026, [[big(270_001), f3, o3]]),
        ("270,000 no", 2026, [[fosterer(270_000, gift_aid=136_000, **SAID_NO), f3, o3]]),
        ("1,000 own 2026", 2026, [[fosterer(1_000), f3, o3]]),
        ("1,000 own 2019", 2019, [[fosterer(1_000), placed(2019, 20160115), born(2019, 20160115)]]),
        ("ended omitted baby 2031", 2031, [[fosterer(30_000), b31]]),
        ("ended omitted two babies 2031", 2031, [[fosterer(30_000), b31, b31]]),
        ("low carer, partner ended omitted 2031", 2031, [[fosterer(1_000), p30, b31, o31]]),
        ("low carer, partner ended no 2031", 2031, [[fosterer(1_000), person(30_000, **SAID_NO), b31, o31]]),
        ("fostering 25,000 omitted", 2026, [[fosterer(0, self_employment_income=25_000), f3, o3]]),
        ("fostering 25,000 omitted 2031", 2031, [[fosterer(0, self_employment_income=25_000), b31, b31]]),
        ("fosters only 0", 2026, [[fosterer(0, **SAID_NO), f3, o3]]),
        ("fosters only 1,000", 2026, [[fosterer(0, self_employment_income=1_000, **SAID_NO), f3, o3]]),
        ("ended 1,000", 2026, [[fosterer(1_000, **SAID_NO), f3, o3]]),
        ("breaks even with hours", 2026, [[fosterer(0, self_employment_income=0, hours_worked=900), f3, o3]]),
        ("profit of 1", 2026, [[fosterer(0, self_employment_income=1), f3, o3]]),
        ("loss with hours", 2026, [[fosterer(0, trading_loss=500, hours_worked=900), f3, o3]]),
        ("loss without hours", 2026, [[fosterer(0, trading_loss=500), f3, o3]]),
        ("no agreement, ended", 2026, [[fosterer(30_000, **SAID_NO), placed(2026, three, False), o3]]),
        ("critical worker 2020", 2020, [[fosterer(110_000), placed(2020, 20170115), born(2020, 20170115)]]),
        ("ended own 2022", 2022, [[fosterer(30_000, **SAID_NO), placed(2022, 20190115), born(2022, 20190115)]]),
        ("ordinary parent 100,000.01 2031", 2031, [[person(100_000.01), born(2031, 20280115)]]),
        ("#3350 alone", 2026, [[person(30_000, **{LEAVE: True}), person(0, **{UNABLE: True}), ob]]),
        ("no from the unable carer, partner on leave", 2026, [[fosterer(0, **{UNABLE: True, NO: False}), person(0, **{LEAVE: True, UNABLE: True}), f3, ob]]),
        ("partner ended, unable carer 30,000", 2026, [[fosterer(30_000), person(30_000, **{UNABLE: True, NO: False}), f3, o3]]),
        ("qualifying care", 2026, [[fosterer(0, self_employment_income=25_000, **SAID_NO), placed(2026, 20200115)]]),
        ("benefits in kind only", 2026, [[fosterer(0, company_car_benefit=5_000, hours_worked=900), f3, o3]]),
        ("sick pay only, on leave", 2026, [[fosterer(0, statutory_sick_pay=5_000, **{LEAVE: True}), f3, o3]]),
        ("negative profit", 2026, [[fosterer(0, self_employment_income=-500, hours_worked=900), f3, o3]]),
        ("negative profit no hours", 2026, [[fosterer(0, self_employment_income=-500), f3, o3]]),
    ]
    return rows


def test_named():
    rows = named()
    outs = KIDS + ["income_tax", "ni_class_4", "adjusted_net_income"]
    jobs = [{"year": y, "homes": [["LONDON", fams, {}]], "outs": outs} for _, y, fams in rows]
    got = run(jobs)
    lines = []
    for i, (label, year, fams) in enumerate(rows):
        kids = [n for n, p in enumerate(q for f in fams for q in f) if "date_of_birth" in p]
        lines.append(f"{label} {year}")
        for v in ("main", "was", "head"):
            g = got[v][i]
            lines.append(f"   {v:5} " + " ; ".join(f"top {g[TOP][n]} gross {g[GROSS][n]} targeted {g[TARGET][n]} universal {g[UNIVERSAL][n]}" for n in kids) + f" | tax {g['income_tax'][0]} c4 {g['ni_class_4'][0]} ani {g['adjusted_net_income'][0]}")
    show(lines)


if __name__ == "__main__":
    todo = json.loads(Path(sys.argv[1]).read_text())
    Path(sys.argv[2]).write_text(json.dumps([compute(j) for j in todo]))

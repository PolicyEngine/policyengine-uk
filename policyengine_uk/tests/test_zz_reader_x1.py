"""Throwaway for #3335: old and new files on drawn employees, against a payday sum. Always fails with a table."""
import datetime as dt
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent / "zz_x1"))
import zz_lib as z

ST = {2015: 156, 2016: 156, 2017: 157, 2018: 162, 2019: 166, 2020: 169, 2021: 170, 2022: 175, 2023: 175, 2024: 175}
UST = {2015: 815, 2016: 827, 2017: 866, 2018: 892, 2019: 962, 2020: 962}
RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
OUT = ["ni_class_1_employer", "ni_employer", "employment_income", "household_net_income", "gov_balance", "income_tax", "national_insurance", "universal_credit"]
COST = ["ni_class_1_employer", "employment_income", "baseline_employer_cost", "adjusted_employer_cost", "employer_cost", "employer_ni_fixed_employer_cost_change", "household_net_income"]


def turns(birth, n):
    try:
        return birth.replace(year=birth.year + n)
    except ValueError:
        return birth.replace(year=birth.year + n, day=28)


def age_on(birth, day):
    n = day.year - birth.year
    return n if turns(birth, n) <= day else n - 1


def paydays(y):
    return [dt.date(y, m + 1, 1) - dt.timedelta(1) for m in range(4, 12)] + [dt.date(y, 12, 31)] + [dt.date(y + 1, m + 1, 1) - dt.timedelta(1) for m in range(1, 4)]


def hand(y, birth, pay, app, dated=True):
    """annual limits spread over 12 paydays, the rate and age of each payday"""
    st = 52 * ST.get(y, 0) if y < 2025 else 5_000
    st = {2021: 8_840, 2022: 9_100, 2023: 9_100, 2024: 9_100}.get(y, st)
    ust = 52 * UST[y] if y in UST else 50_270
    t = 0.0
    for d in paydays(y):
        a = age_on(birth, d)
        if a < 16:
            continue
        r = 0.15 if y >= 2025 else 0.138
        if y == 2022 and (d < dt.date(2022, 11, 6) or not dated):
            r = 0.1505
        zero = a < 21 or (app and a < 25 and y >= 2016)
        t += r * max(0.0, pay - (ust if zero else st)) / 12
    return t


def homes(rng, n, y, how):
    out = []
    for _ in range(n):
        units = []
        for _u in range(1 if rng.random() < 0.7 else 2):
            ps = []
            for i in range(1 + (rng.random() < 0.5)):
                a = z.pick(rng, 15, 16, 20, 21, 24, 25, 40, 70) if i == 0 else int(rng.integers(17, 60))
                p = {"age": a, "employment_income": z.pick(rng, z.money(rng, 0, 12_000), z.money(rng, 5_000, 60_000), z.money(rng, 40_000, 130_000), 5_000.0, 9_100.0, 50_270.0, -700.0, 0.0), "is_apprentice": bool(rng.random() < 0.4)}
                birth = dt.date(y - a, 10, 6) - dt.timedelta(int(rng.integers(0, 365)))
                if how == "dob":
                    if age_on(birth, dt.date(y, 10, 6)) != a:
                        birth += dt.timedelta(2)
                    p["date_of_birth"] = int(birth.strftime("%Y%m%d"))
                if rng.random() < 0.1 and p["employment_income"] > 20_000:
                    p["pension_contributions_via_salary_sacrifice"] = z.money(rng, 0, 6_000)
                if rng.random() < 0.1:
                    p["employer_pension_contributions"] = z.money(rng, 0, 6_000)
                ps.append(p)
            units.append({"people": ps, "at": {}})
        out.append({"units": units, "at": {"region": z.pick(rng, *z.REGIONS)}})
    return out


def people(hs):
    return [p for h in hs for u in h["units"] for p in u["people"]]


def test_table():
    jobs = {}
    for y in range(2015, 2032):
        jobs[y, "dob"] = dict(homes=homes(np.random.default_rng(y), 260, y, "dob"), year=y, vars=OUT)
        jobs[y, "age"] = dict(homes=homes(np.random.default_rng(y + 99), 120, y, "age"), year=y, vars=OUT)
    for y in (2016, 2022, 2025, 2026):
        for name, ref in {
            "rate 17%": {RATE: {str(y): 0.17}},
            "rate 0": {RATE: {str(y): 0.0}},
            "ST 100": {"gov.hmrc.national_insurance.class_1.employer_scale[1].threshold": {str(y): 100}},
            "UST 700": {"gov.hmrc.national_insurance.class_1.thresholds.upper_secondary_threshold": {str(y): 700}},
            "under 23": {"gov.hmrc.national_insurance.class_1.secondary_zero_rate_age_limits.under_21_group": {str(y): 23}},
        }.items():
            jobs[y, "ref", name] = dict(homes=homes(np.random.default_rng(y + 7), 160, y, "dob"), year=y, vars=COST, reform=ref)
    old, new = z.run_all(jobs)
    lines = []
    for key, job in jobs.items():
        y, hs = key[0], job["homes"]
        ps = people(hs)
        a, b = old[key], new[key]
        if key[1] == "ref":
            for tag, got in (("old", a), ("new", b)):
                if tag == "new":
                    gap = np.abs(got["baseline_employer_cost"][1] - got["adjusted_employer_cost"][1])
                    gap2 = np.abs(got["baseline_employer_cost"][1] - got["employer_cost"][1]) if "employer_cost" in got else gap * 0
                    i = int(np.argmax(gap))
                    lines.append(f"{key} new cost gap max {gap.max():.2f}/{gap2.max():.2f} over 6p {(gap > 0.06).sum()}; pay moved {(np.abs(got['employer_ni_fixed_employer_cost_change'][1]) > 0.005).sum()} worst {ps[i] if gap.max() > 0.06 else ''}"[:395])
                else:
                    gap = np.abs(got["baseline_employer_cost"][1] - got["adjusted_employer_cost"][1])
                    lines.append(f"{key} old gap max {gap.max():.2f} over 6p {(gap > 0.06).sum()}")
            continue
        no, nn = a["ni_class_1_employer"][1], b["ni_class_1_employer"][1]
        if key[1] == "age":
            lines.append(f"{key} whole ages: {len(ps)} people, any output moved {len(z.changed(hs, a, b, OUT, 0))}")
            continue
        k, bad = Counter(), []
        for i, p in enumerate(ps):
            if p.get("pension_contributions_via_salary_sacrifice") or p.get("employer_pension_contributions"):
                k["skipped"] += 1
                if abs(no[i] - nn[i]) > 0.005:
                    k["skipped moved"] += 1
                continue
            s = str(p["date_of_birth"])
            birth = dt.date(int(s[:4]), int(s[4:6]), int(s[6:]))
            ages = {(x := age_on(birth, d), x < 16, x < 21, x < 25 and p["is_apprentice"] and y >= 2016)[1:] for d in paydays(y)}
            split = len(ages) > 1
            t = hand(y, birth, p["employment_income"], p["is_apprentice"])
            k["n"] += 1
            k["split year"] += split
            k["old off"] += abs(no[i] - t) > 0.05
            k["new off"] += abs(nn[i] - t) > 0.05
            k["new off, split"] += split and abs(nn[i] - t) > 0.05
            k["moved"] += abs(no[i] - nn[i]) > 0.005
            k["moved, not split"] += (not split) and no[i] != nn[i]
            k["up"] += nn[i] > no[i] + 0.005
            if split and abs(nn[i] - t) > 0.05 or abs(nn[i] - t) > abs(no[i] - t) + 0.05:
                bad.append((p, "hand", round(t, 2), "old", round(no[i], 2), "new", round(nn[i], 2)))
        ch = z.changed(hs, a, b, OUT)
        lines.append(f"{y} dob {dict(k)} vars {dict(Counter(v for c in ch.values() for v in c))} further or off {len(bad)}"[:395])
        lines += [f"   {x}"[:395] for x in bad[:1]]
    pytest.fail("\n".join(lines), pytrace=False)

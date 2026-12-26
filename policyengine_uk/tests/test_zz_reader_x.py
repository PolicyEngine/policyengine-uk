"""Throwaway comparison of main with this commit. Not for merging."""

import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pytest

MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
HERE = Path(__file__).resolve().parents[2]
W = Path(__file__).parent / "zz_reader_x_worker.py"
sys.path.insert(0, str(W.parent))
N = 80


def both(tmp, years):
    old = tmp / "main"
    subprocess.run(["git", "init", "-q", str(old)], check=True)
    subprocess.run(["git", "-C", str(old), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], check=True)
    subprocess.run(["git", "-C", str(old), "checkout", "-q", "FETCH_HEAD"], check=True)
    got, procs = [], []
    for name, tree in (("old", old), ("new", HERE)):
        out = tmp / f"{name}.npz"
        procs.append((out, tree, subprocess.Popen([sys.executable, str(W), str(out), ",".join(map(str, years)), str(N)], cwd=tree, env=dict(os.environ, PYTHONPATH=str(tree)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    for out, tree, p in procs:
        log = p.communicate()[0]
        assert p.returncode == 0, log[-3000:]
        assert log.startswith(str(tree)) or str(tree) in log, log[:500]
        got.append(dict(np.load(out)))
    return got


@pytest.mark.parametrize("years", [(2015, 2016), (2018, 2021, 2023), (2024, 2026), (2027, 2029, 2031)])
def test_compare(tmp_path, years):
    import zz_reader_x_worker as w

    old, new = both(tmp_path, years)
    lines = []
    for key in sorted({k.rsplit("|", 1)[0] for k in new}):
        year, region, reform = key.split("|")
        homes = w.draw(np.random.default_rng([int(year), w.NATIONS.index(region), 77]), w_n(new, key))
        people = [(h, b, m) for h, (k, bens) in enumerate(homes) for b, mem in enumerate(bens) for m in range(len(mem))]
        f = lambda p: homes[p[0]][1][p[1]][p[2]]
        g = {v: new[f"{key}|{v}"] for v in w.OUT_P + w.OUT_B + w.OUT_H + ["gift_aid_charge"]}
        o = {v: old[f"{key}|{v}"] for v in w.OUT_P + w.OUT_B + w.OUT_H}
        d = g["income_tax"] - o["income_tax"]
        gift = np.array([f(p)["gift_aid"] for p in people])
        div = np.array([f(p)["dividend_income"] for p in people])
        ras = np.array([f(p)["personal_pension_contributions"] for p in people])
        rate = 0.25 if reform else 0.2
        A = np.maximum(gift, 0) * rate / (1 - rate)
        tax = np.maximum(0, g["income_tax_pre_charges"] - (g["income_tax_reductions"]))
        oc = np.array([f(p)["other_tax_credits"] for p in people])
        cred = 0
        if year == "2015":
            cred = 0.1 * np.maximum(0, new[f"{key}|taxable_dividend_income"] - new[f"{key}|received_allowances_dividend_income"])
        want = np.maximum(0, A - tax - cred - np.maximum(0, g["capital_gains_tax"]))
        simple = (ras == 0) & (oc == 0)
        bad = simple & (abs(want - g["gift_aid_charge"]) > 0.02)
        donors_home = {p[0] for p, x in zip(people, gift) if x > 0}
        moved = abs(d) > 0.01
        nogift = [i for i in np.flatnonzero(moved) if people[i][0] not in donors_home]
        el = np.flatnonzero(o["makes_marriage_allowance_election"] != g["makes_marriage_allowance_election"])
        ms = {v: f"{int((abs(g[v] - o[v]) > 0.01).sum())}:{(g[v] - o[v]).min():.0f}/{(g[v] - o[v]).max():.0f}" for v in w.OUT_B + w.OUT_H + ["capital_gains_tax", "income_tax_before_winter_fuel_payment_charge", "uses_property_allowance", "winter_fuel_payment_charge"] if (abs(g[v] - o[v]) > 0.01).any()}
        lines.append(f"{key} n={len(people)} charged={int((g['gift_aid_charge'] > 0.01).sum())} up={int((d > .01).sum())} max{d.max():.2f} down={int((d < -.01).sum())} min{d.min():.2f} mism={int(bad.sum())} moved_nogift_home={len(nogift)}(div {sum(div[i] > 0 for i in nogift)}) elect={len(el)} {ms}"[:390])
        for i in list(np.flatnonzero(bad))[:2]:
            lines.append(f"   BAD {homes[people[i][0]][0]} {dict((k, v) for k, v in f(people[i]).items() if v)} want {want[i]:.2f} got {g['gift_aid_charge'][i]:.2f}"[:390])
        pick = [i for i in np.flatnonzero(d < -0.01) if year != "2015"][:2] + [i for i in nogift if year != "2015"][:2]
        for i in pick:
            same = [j for j, p in enumerate(people) if p[:2] == people[i][:2]]
            lines.append(("   DOWN " if d[i] < 0 else "   NOGIFT ") + " || ".join(f"{dict((k, v) for k, v in f(people[j]).items() if v)} IT {o['income_tax'][j]:.2f}>{g['income_tax'][j]:.2f}" for j in same)[:380])
    pytest.fail("\n".join(lines), pytrace=False)


def w_n(new, key):
    return len(new[f"{key}|household_net_income"])


CASES_2015 = [
    # label, cash dividend, wages; statutory tax and cash net worked out below
    (9000.0, 0.0), (9000.0, 20000.0), (4500.0, 20000.0), (45000.0, 20000.0), (90000.0, 0.0), (180000.0, 50000.0), (900.0, 60000.0),
]


def statute_2015(cash, wages):
    """ITA 2007 ss. 8, 10, 13, 16, 35 and ITTOIA 397-398, by hand."""
    gross = cash / 0.9
    total = gross + wages
    pa = max(0, 10600 - max(0, total - 100000) / 2)
    w = max(0, wages - pa)
    dv = max(0, gross - max(0, pa - wages))
    tw = 0.2 * min(w, 31785) + 0.4 * max(0, min(w, 150000) - 31785) + 0.45 * max(0, w - 150000)
    top = w + dv
    band = lambda lo, hi: max(0, min(top, hi) - max(w, lo))
    td = 0.1 * band(0, 31785) + 0.325 * band(31785, 150000) + 0.375 * band(150000, 1e12)
    return tw + td - 0.1 * dv, gross


def test_dividends_2015_without_a_gift():
    from policyengine_uk import Simulation

    lines = ["2015-16 no gift: cash wages | law tax, cash net before NI | entered gross: tax, hbai net+NI | entered cash: tax, net+NI"]
    for cash, wages in CASES_2015:
        law, gross = statute_2015(cash, wages)
        row = f"{cash:.0f} {wages:.0f} | {law:.2f} {cash + wages - law:.2f} |"
        for entry in (gross, cash):
            s = Simulation(situation=dict(people={"p": {"age": {2015: 45}, "dividend_income": {2015: entry}, "employment_income": {2015: wages}}}, benunits={"b": {"members": ["p"], "would_claim_uc": {2015: False}}}, households={"h": {"members": ["p"], "region": {2015: "LONDON"}}}))
            c = lambda v: float(s.calculate(v, 2015)[0])
            row += f" {c('income_tax'):.2f} {c('hbai_household_net_income') + c('national_insurance'):.2f} |"
        lines.append(row)
    pytest.fail("\n".join(lines), pytrace=False)

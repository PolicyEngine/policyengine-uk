"""Throwaway comparison of three commits on drawn made-up homes."""
import os, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
import pytest

COMMITS = {
    "main": "3099b82e2318560c8c168aa53ed5e04f21f2e03b",
    "before": "4520b43c2a506f53f49f73548807bd97db895f0c",
    "head": "0bd9ff90ce86342c77ee0329d561082786f92a16",
}
CHILD = r'''
import random, sys, pickle
import numpy as np
import policyengine_uk
print(policyengine_uk.__file__)
from policyengine_uk import Simulation
from policyengine_uk.system import system
which, out = sys.argv[1:]
LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196}
PRE = "income_tax_before_winter_fuel_payment_charge"
P = ["carers_allowance_supplement", "scottish_carer_supplement", "carers_allowance", "carer_support_payment", "income_tax",
     "legacy_means_test_income_tax", "legacy_means_test_deducted_income_tax", "national_insurance", "student_loan_repayment"]
B = ["income_support", "jsa_income", "esa_income", "pension_credit", "housing_benefit", "universal_credit", "tax_credits",
     "council_tax_benefit", "income_support_applicable_income", "pension_credit_income", "housing_benefit_applicable_income",
     "council_tax_reduction_applicable_income", "uc_earned_income", "uc_unearned_income"]
H = ["household_net_income", "hbai_household_net_income", "household_benefits", "gov_spending"]
def adult(r, year, old, carer):
    lim = LIMIT.get(year, 204) * 52
    p = {"age": r.choice([66, 70, 76, 86]) if old else r.choice([18, 25, 40, 58, 64])}
    p["care_hours"] = r.choice([35, 35, 40, 0]) if carer else r.choice([0, 0, 34, 35])
    p["employment_income"] = r.choice([0, 0, 0, 900, 6000, 9000, lim, lim + 0.52, lim + 60, 12570, 25000, 60000])
    if r.random() < .25: p["self_employment_income"] = r.choice([-4000, 500, 3000, 12000])
    if old or r.random() < .3: p["private_pension_income"] = r.choice([0, 3000, 7651.4, 8200, 9500, 12000, 15000, 30000])
    if old: p["state_pension"] = r.choice([0, 0, 1000, 3000, 4000, 9000])
    if r.random() < .4: p["savings_interest_income"] = r.choice([0, 400, 1000, 5000, 6000])
    if r.random() < .25: p["dividend_income"] = r.choice([400, 2000, 5000])
    if r.random() < .15: p["property_income"] = r.choice([-1000, 900, 12000])
    if r.random() < .1: p["benefits_in_kind"] = 1500
    if r.random() < .1: p["miscellaneous_income"] = 1500
    return p
def draw(year, n, seed, scots=.6):
    r = random.Random(seed)
    homes = []
    for i in range(n):
        fams = []
        for f in range(2 if r.random() < .25 else 1):
            old = r.random() < .5
            people = [adult(r, year, old, True)]
            if r.random() < .5: people.append(adult(r, year, r.random() < .8 if old else r.random() < .1, r.random() < .3))
            for c in range(r.choice([0, 0, 0, 1, 3])): people.append({"age": r.choice([1, 8, 15]), "care_hours": 0})
            bu = {"would_claim_uc": r.random() < .3}
            if not bu["would_claim_uc"]:
                for x in ("income_support_reported", "esa_income_reported", "jsa_income_reported", "child_tax_credit_reported", "working_tax_credit_reported"):
                    if r.random() < .3: people[0][x] = 1
            fams.append((people, bu))
        nation = "SCOTLAND" if r.random() < scots else r.choice(["ENGLAND", "WALES", "NORTHERN_IRELAND"])
        ten = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        h = {"country": nation, "tenure_type": ten, "council_tax": r.choice([900, 1500, 2500])}
        if ten != "OWNED_OUTRIGHT": h["rent"] = r.choice([4000, 9000, 14000])
        homes.append((fams, h))
    return homes
def build(year, homes, everyone=None, reform=None):
    at = lambda d: {k: {year: v} for k, v in d.items()}
    people, bus, hhs = {}, {}, {}
    k = 0
    for i, (fams, h) in enumerate(homes):
        names = []
        for f, (ps, bu) in enumerate(fams):
            mine = []
            for j, p in enumerate(ps):
                n = f"p{i}_{f}_{j}"
                extra = everyone(k, p) if everyone else {}
                k += 1
                people[n] = at({**p, **extra}); mine.append(n)
            bus[f"b{i}_{f}"] = {"members": mine, **at(bu)}; names += mine
        hhs[f"h{i}"] = {"members": names, **at(h)}
    return Simulation(situation={"people": people, "benunits": bus, "households": hhs}, reform=reform)
def measure(sim, year):
    # each measure as a value per home
    return {v: np.asarray(sim.calculate(v, year, map_to="household"), dtype=float) for v in P + B + H if v in system.variables}
res = {}
def go(key, year, homes, **k):
    try: res[key] = (homes, measure(build(year, homes, **k), year))
    except Exception as e: res[key] = (homes, repr(e)[:300])
def zero(k, p):
    z = {"scottish_carer_supplement": 0}
    if which != "main": z["carers_allowance_supplement"] = 0
    return z
for year in range(2015, 2031):
    homes = draw(year, 260, 4400 + year)
    go(("plain", year), year, homes)
    go(("zero", year), year, homes, everyone=zero)
for year in (2018, 2022, 2024, 2026):
    homes = draw(year, 160, 55 + year)
    # tax entered by the user for everyone, from the same fixed draws
    r1 = random.Random(5); amounts = [r1.choice([0, 0, 100, 700, 2000, 3500]) for _ in range(5000)]
    r2 = random.Random(6); other = [r2.choice([0, 0, 50, 700, 2000, 9000]) for _ in range(5000)]
    go(("entered pre-charge tax", year), year, homes, everyone=lambda k, p: {PRE: amounts[k]})
    go(("entered counted tax", year), year, homes, everyone=lambda k, p: {"legacy_means_test_income_tax": other[k]})
    go(("entered both", year), year, homes, everyone=lambda k, p: {PRE: amounts[k], "legacy_means_test_income_tax": min(amounts[k], other[k])})
    go(("entered no-earnings tax", year), year, homes, everyone=lambda k, p: {"pension_credit_income_tax_without_earnings": other[k]})
    go(("part 2 capital", year), year, homes, everyone=lambda k, p: {"part_2_capital_income": (0, 0, 800, 3000)[k % 4], "miscellaneous_income": (0, 500, 800, 3000)[k % 4]})
    go(("saved Carer's Allowance", year), year, homes, everyone=lambda k, p: {"carers_allowance": 3000 if p["care_hours"] >= 35 else 0, "carer_support_payment": 0})
    go(("payroll report", year), year, homes, everyone=lambda k, p: {"employment_income_tax_paid": p.get("employment_income", 0) * .1})
    go(("reform", year), year, homes, reform={"gov.social_security_scotland.carer_support_payment.supplement": {f"{year}-01-01.2100-12-31": 25}, "gov.hmrc.income_tax.allowances.personal_allowance.amount": {f"{year}-01-01.2100-12-31": 9000}})
pickle.dump(res, open(out, "wb"))
'''


def test_compare():
    import pickle

    top = Path(tempfile.mkdtemp())
    (top / "child.py").write_text(CHILD)
    procs = {}
    for name, sha in COMMITS.items():
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", sha], check=True)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(top / name), sha], check=True)
        env = {**os.environ, "PYTHONPATH": str(top / name), "OMP_NUM_THREADS": "1"}
        procs[name] = subprocess.Popen([sys.executable, str(top / "child.py"), name, str(top / f"{name}.pkl")], cwd=top, env=env, stdout=open(top / f"{name}.txt", "w"), stderr=subprocess.STDOUT)
    for name, p in procs.items():
        if p.wait(): pytest.fail(name + (top / f"{name}.txt").read_text()[-2500:])
    lines = [(top / f"{n}.txt").read_text().split("\n")[0][-60:] for n in COMMITS]
    data = {n: pickle.load(open(top / f"{n}.pkl", "rb")) for n in COMMITS}
    M, Q, D = data["main"], data["before"], data["head"]
    SUP = "carers_allowance_supplement", "scottish_carer_supplement"
    AWARDS = "income_support", "jsa_income", "esa_income", "pension_credit", "housing_benefit", "council_tax_benefit", "universal_credit", "tax_credits"
    PAID = {2018: 442, 2019: 452.4, 2020: 690.3, 2021: 694.2, 2022: 491.4, 2023: 541, 2024: 577.2, 2025: 587}
    # 1. head against the commit before the repair
    n = bad = 0
    for key in D:
        a, b = Q[key][1], D[key][1]
        if isinstance(a, str) or isinstance(b, str):
            lines.append(f"ERR {key} before={a if isinstance(a, str) else 'ok'} head={b if isinstance(b, str) else 'ok'} main={M[key][1] if isinstance(M[key][1], str) else 'ok'}"[:380]); continue
        n += len(D[key][0]) ; moved = {}
        for v in b:
            d = b[v] - a[v]
            if (np.abs(d) > .005).any(): moved[v] = (int((np.abs(d) > .005).sum()), round(float(d.min()), 2), round(float(d.max()), 2))
        if moved: bad += 1; lines.append(f"HEAD-BEFORE {key} {moved}"[:380])
    lines.append(f"head-before: {n} homes in {len(D)} runs, {bad} runs with a move")
    # what moved between before and head
    for key in D:
        if key[0] != "entered counted tax": continue
        a, b, m = Q[key][1], D[key][1], M[key][1]
        import random
        r2 = random.Random(6); other = [r2.choice([0, 0, 50, 700, 2000, 9000]) for _ in range(5000)]
        k = 0
        for i, (fams, h) in enumerate(D[key][0]):
            n_ = sum(len(f[0]) for f in fams); mine = other[k:k + n_]; k += n_
            if abs(b["household_net_income"][i] - a["household_net_income"][i]) > .01:
                lines.append(f"  FLOOR {key[1]} home{i} entered {mine} tax {b['income_tax'][i]:.0f}; net main {m['household_net_income'][i]:.2f} before {a['household_net_income'][i]:.2f} head {b['household_net_income'][i]:.2f}; PC {m['pension_credit'][i]:.2f}/{a['pension_credit'][i]:.2f}/{b['pension_credit'][i]:.2f} sup {b[SUP[0]][i]+b[SUP[1]][i]:.1f}")
    shown = 0
    for key in D:
        kind, year = key
        m, h = M[key][1], D[key][1]
        if isinstance(m, str) or isinstance(h, str) or kind == "zero": continue
        homes = D[key][0]
        nation = np.array([x[1]["country"] for x in homes])
        earns = np.array([any(p.get("employment_income", 0) or p.get("self_employment_income", 0) for f in x[0] for p in f[0]) for x in homes])
        d = h["household_net_income"] - m["household_net_income"]
        anymove = np.zeros(len(homes), bool)
        for v in m: anymove |= np.abs(h[v] - m[v]) > .02
        out = int((anymove & (nation != "SCOTLAND")).sum())
        paid = h[SUP[0]]
        lines.append(f"{kind} {year}: move {int(anymove.sum())} non-Scots {out}; paid {int((paid > 0).sum())}; gain {int((d > .01).sum())} max {d.max():.2f}; lose {int((d < -.01).sum())} max {d.min():.2f}")
        if kind == "plain":
            mult = paid / PAID.get(year, 1)
            wrong = int((np.abs(mult - np.round(mult)) > 1e-4).sum()) if year in PAID else int((paid != 0).sum())
            z, mz = D["zero", year][1], M["zero", year][1]
            zd = max(float(np.abs(z[v] - mz[v]).max()) for v in mz)
            both = h[SUP[0]] + h[SUP[1]]
            nosup = int(((both == 0) & anymove).sum())
            up = [0, 0]; down = [0, 0]; closer = 0; worst = []
            for v in AWARDS:
                off_h, off_m = np.abs(h[v] - z[v]), np.abs(m[v] - mz[v])
                closer += int((off_h < off_m - .02).sum())
                for i in np.flatnonzero(off_h > off_m + .02):
                    (up if h[v][i] > m[v][i] else down)[int(earns[i])] += 1
                    if h[v][i] < m[v][i] or not earns[i]: worst.append((v, int(i), round(float(m[v][i]), 2), round(float(h[v][i]), 2), round(float(z[v][i]), 2)))
            # losers whose loss is not the end of a deduction the tests don't allow
            odd = [int(i) for i in np.flatnonzero(d < -.01) if any(abs(h[v][i] - z[v][i]) > abs(m[v][i] - mz[v][i]) + .02 for v in AWARDS)]
            lines[-1] += f"; wrong sums {wrong}; zero gap {zd:.3f}; movers without supplement {nosup}; awards nearer to nil-supplement award {closer}, further up {up} down {down} [no pay, pay]; odd losers {len(odd)}"
            for v, i, a, b, c in worst[:3]:
                if shown < 14: shown += 1; lines.append(f"  FAR {year} {v} home{i} main {a} head {b} nosup {c} net {d[i]:.2f} {homes[i]}"[:395].replace("'", ""))
    pytest.fail("\n" + "\n".join(lines))

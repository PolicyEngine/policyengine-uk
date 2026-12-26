"""Throwaway: amounts on two commits. Not for merging."""
import json, os, random, subprocess, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

MAIN = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
HERE = Path(__file__).resolve()


def grown(pay, age=39, **x):
    return dict(age=age, employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True, **x)


def kid(born, year, spend, **x):
    age = year - born // 10000 - (1006 < born % 10000)
    return dict(age=age, date_of_birth=born, childcare_expenses=spend, is_parent=False, is_claimant_or_partner=False, **x)


STU = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
D = dict(dla_sc_category="MIDDLE")
NO = dict(would_claim_uc=False)
Q = "tax_free_childcare_eligible_declaration_periods"


def named():
    y = 2026
    L = {}
    ELEM = dict(uc_childcare_element=0, WTC_childcare_element=0, would_claim_uc=False)
    st = lambda *k: [grown(14000, **STU), *k]
    a13 = dict(kid(20130505, y, 5200), age=13)
    dis = dict(is_disabled_for_benefits=True)
    L["S a13 none"] = (y, "LONDON", [(st(a13), ELEM)])
    L["S a13 none real element"] = (y, "LONDON", [(st(a13), NO)])
    L["S a13 DLA"] = (y, "LONDON", [(st(dict(a13, **D)), ELEM)])
    L["S a13 DLA notfc"] = (y, "LONDON", [(st(dict(a13, **D)), {**ELEM, "would_claim_tfc": False})])
    L["S a13 DLA q1"] = (y, "LONDON", [(st(dict(a13, **D)), {**ELEM, Q: 1})])
    L["S a13 dis q1"] = (y, "LONDON", [(st(dict(a13, **dis)), {**ELEM, Q: 1})])
    L["S a5 q1"] = (y, "LONDON", [(st(dict(a13, age=5, date_of_birth=20210201)), {**ELEM, Q: 1})])
    L["S a5"] = (y, "LONDON", [(st(dict(a13, age=5, date_of_birth=20210201)), ELEM)])
    L["S a11"] = (y, "LONDON", [(st(kid(20150505, y, 5200)), ELEM)])
    L["S a5+a13 q2"] = (y, "LONDON", [(st(kid(20210201, y, 5200), a13), {**ELEM, Q: 2})])
    for pay in range(40000, 62000, 1000):
        L[f"Lon22 a6 {pay}"] = (2022, "LONDON", [([grown(pay), kid(20160901, 2022, 10000)], {})])
    for pay in range(40000, 62000, 1000):
        L[f"Lon23 a6 {pay}"] = (2023, "LONDON", [([grown(pay), kid(20170901, 2023, 10000)], {})])
    for pay in range(44000, 70000, 500):
        L[f"Scot26 a4 dis {pay}"] = (y, "SCOTLAND", [([grown(pay), kid(20220401, y, 12000, **dis)], {})])
    for pay in range(44000, 76000, 500):
        L[f"Scot26 a2 {pay}"] = (y, "SCOTLAND", [([grown(pay), kid(20240401, y, 14000)], {})])
    for pay in range(14000, 32000, 1000):
        L[f"Lon26 stu a6 nocc {pay}"] = (y, "LONDON", [([grown(pay, **STU), kid(20200901, y, 10000)], dict(would_claim_uc_childcare=False))])
    return L


def spread(year, entered, n=1500):
    r = random.Random(f"{year}-{entered}")
    out = []
    for _ in range(n):
        region = r.choice(["LONDON", "LONDON", "SCOTLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        couple = r.random() < 0.4
        student = region == "LONDON" and r.random() < 0.4
        pay = r.choice([12000, 14000, 18000, 24000, 30000, 36000, 42000, 45000, 48000, 52000, 56000, 60000, 70000])
        spend = r.choice([2500, 5200, 10000, 20000])
        older = r.choice([3, 6, 11, 13, 13, 16])
        dis = r.choice(["none", "none", "dla", "dla", "entered", "both"])
        x = {}
        if dis in ("dla", "both"):
            x = dict(pip_dl_category="STANDARD") if older == 16 else dict(D)
        if dis in ("entered", "both"):
            x["is_disabled_for_benefits"] = True
        born = (year - older) * 10000 + 505 - (10000 if older == 16 else 0) + (500 if older == 16 else 0)
        kids = [kid(born, year, spend, **x)]
        second = r.random() < 0.4
        if second:
            kids.append(kid((year - 5) * 10000 + 505, year, spend))
        who = [grown(pay * (0.6 if couple else 1), **(STU if student else {}))]
        if couple:
            who.append(grown(pay * 0.5, 37))
        claims = r.random() < 0.6
        f = dict(would_claim_uc=claims)
        if student and r.random() < 0.5:
            f["would_claim_uc_childcare"] = False
        if entered is not None:
            f[Q] = entered
        out.append((region, [(who + kids, f)], dict(region=region, couple=couple, student=student, pay=pay, spend=spend, older=older, dis=dis, second=second, claims=claims, nocc="would_claim_uc_childcare" in f, rent=r.choice([0, 9600]))))
    return out


def run(year, homes):
    from policyengine_uk import Simulation
    from policyengine_uk.programs import budget_variables

    P, B, H = {}, {}, {}
    for h, home in enumerate(homes):
        region, fams = home[0], home[1]
        mem = []
        for f, (people, ins) in enumerate(fams):
            names = [f"p{h}_{f}_{i}" for i in range(len(people))]
            for nm, p in zip(names, people):
                P[nm] = {k: {year: v} for k, v in p.items()}
            B[f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in ins.items()}}
            mem += names
        H[f"h{h}"] = {"members": mem, "region": {year: region}}
        if len(home) > 2:
            H[f"h{h}"]["council_tax"] = {year: 1500}
            H[f"h{h}"]["rent"] = {year: home[2]["rent"]}
    sim = Simulation(situation=dict(people=P, benunits=B, households=H))
    names = ["household_net_income", "household_tax", "warm_home_discount", *budget_variables("benefit")]
    return {n: np.asarray(sim.calculate(n, year, map_to="household"), dtype=float) for n in names}


def worker(year, entered, out):
    import policyengine_uk

    res = {"where": np.array(str(policyengine_uk.__file__))}
    if year == "named":
        for i, (y, region, fams) in enumerate(named().values()):
            for k, v in run(y, [(region, fams)]).items():
                res[f"{i}|{k}"] = v
    elif entered.startswith("F"):
        homes = spread(int(year), None if entered == "FNone" else int(entered[1:]))
        for h in homes:
            h[1][0][1]["forgoes_universal_credit_for_tax_free_childcare"] = True
        res.update(run(int(year), homes))
    else:
        res.update(run(int(year), spread(int(year), None if entered == "None" else int(entered))))
    np.savez(out, **res)


def test_amounts(tmp_path):
    import pytest

    root = HERE.parents[2]
    old = tmp_path / "main"
    script = tmp_path / "alone" / "amounts_worker.py"
    script.parent.mkdir()
    script.write_text(HERE.read_text())
    sh = lambda *a: subprocess.run(a, cwd=root, check=True, capture_output=True, text=True)
    sh("git", "fetch", "--quiet", "--depth", "1", "origin", MAIN)
    sh("git", "worktree", "add", "--quiet", "--detach", str(old), MAIN)
    jobs = [("named", "None")] + [(y, q) for y in ("2022", "2026") for q in ("None", "FNone", "1", "F1")]
    todo = [(j, w) for j in jobs for w in ("main", "new") if w == "new" or j[0] == "named"]
    live, bad = [], []
    while todo or live:
        while todo and len(live) < 4:
            (y, q), w = todo.pop(0)
            env = dict(os.environ, PYTHONPATH=str(old if w == "main" else root))
            err = open(tmp_path / f"{y}{q}{w}.err", "w")
            live.append((subprocess.Popen([sys.executable, str(script), y, q, str(tmp_path / f"{y}{q}{w}.npz")], cwd=old if w == "main" else root, env=env, stderr=err, stdout=err), y, q, w))
        p, y, q, w = live.pop(0)
        if p.wait():
            bad.append(f"{y} {q} {w}: " + (tmp_path / f"{y}{q}{w}.err").read_text()[-330:].replace("\n", " / "))
    if bad:
        pytest.fail("\n".join(bad)[:3000], pytrace=False)
    lines = []
    load = lambda y, q, w: np.load(tmp_path / f"{y}{q}{w}.npz")
    a, b = load("named", "None", "main"), load("named", "None", "new")
    lines.append(f"M {a['where']} N {b['where']}")
    keys = sorted({k.split("|")[1] for k in a.files if "|" in k})
    for i, label in enumerate(named()):
        moved = [k for k in keys if abs(a[f"{i}|{k}"].sum() - b[f"{i}|{k}"].sum()) > 0.004]
        show = ["household_net_income"] + [k for k in ("tax_free_childcare", "universal_credit", "childcare_grant") if k not in moved] + [k for k in moved if k != "household_net_income"]
        if not moved and not label.startswith("S "):
            continue
        lines.append(f"{label}: " + "; ".join(f"{k[:22]} {a[f'{i}|{k}'].sum():.2f}>{b[f'{i}|{k}'].sum():.2f}" for k in show if k in moved or k == "household_net_income" or a[f"{i}|{k}"].sum() or b[f"{i}|{k}"].sum()))
    for y in ("2022", "2026"):
        for q in ("None", "1"):
            a, b = load(y, q, "new"), load(y, "F" + q, "new")
            homes = spread(int(y), None if q == "None" else int(q))
            gain = b["household_net_income"] - a["household_net_income"]
            hit = [h for h in np.argsort(-gain) if gain[h] > 0.05 and homes[h][2]["claims"] and b["tax_free_childcare"][h] > 0]
            lines.append(f"FORGO {y} {q}: {len(hit)} claimers would have more by forgoing")
            for h in hit[:5]:
                lines.append(f"  {gain[h]:.2f} {homes[h][2]} " + " ".join(f"{k[:16]} {a[k][h]:.0f}>{b[k][h]:.0f}" for k in a.files if k != "where" and abs(a[k][h] - b[k][h]) > 0.02))
    pytest.fail("\n".join(x[:398] for x in lines[:88]), pytrace=False)


if __name__ == "__main__":
    worker(sys.argv[1], sys.argv[2], sys.argv[3])

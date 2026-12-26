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
    """label -> (year, region, families)"""
    y = 2026
    s22 = [grown(60000), kid(20110505, 2022, 20000, **D), kid(20160901, 2022, 20000)]
    s22[1]["age"], s22[2]["age"] = 11, 6
    s26 = [grown(47050), grown(14000, 37), dict(kid(20200901, y, 12000, dla_m_category="LOWER"), age=6)]
    L = {}
    L["a11 none noUC"] = (y, "LONDON", [([grown(60000), kid(20150505, y, 3650)], NO)])
    L["a11 DLA noUC"] = (y, "LONDON", [([grown(60000), kid(20150505, y, 3650, **D)], NO)])
    L["a16 PIP noUC"] = (y, "LONDON", [([grown(60000), kid(20091005, y, 3650, pip_dl_category="STANDARD")], NO)])
    L["a13 DLA noUC 6000"] = (y, "LONDON", [([grown(60000), kid(20130505, y, 6000, **D)], NO)])
    L["a5 DLA noUC 15000"] = (y, "LONDON", [([grown(60000), kid(20210201, y, 15000, **D)], NO)])
    L["a5 entered dis noUC 15000"] = (y, "LONDON", [([grown(60000), kid(20210201, y, 15000, is_disabled_for_benefits=True)], NO)])
    for q in (0, 1, 2, 3, 4):
        L[f"a11+a5 q{q} noUC"] = (y, "LONDON", [([grown(60000), kid(20150505, y, 2000), kid(20200505, y, 2000)], {**NO, Q: q})])
    L["a13 DLA UC 48000"] = (y, "LONDON", [([grown(48000), kid(20130505, y, 10000, **D)], {})])
    L["a13 DLA UC 48000 q1"] = (y, "LONDON", [([grown(48000), kid(20130505, y, 10000, **D)], {Q: 1})])
    L["a13 dis UC 54000 q1"] = (y, "LONDON", [([grown(54000), kid(20130505, y, 10000, is_disabled_for_benefits=True, **D)], {Q: 1})])
    L["Scot22 60000"] = (2022, "SCOTLAND", [(s22, {})])
    L["Scot26 couple"] = (y, "SCOTLAND", [(s26, {})])
    L["Lon22 41000 dla"] = (2022, "LONDON", [([grown(41000), kid(20090505, 2022, 10000, **D)], {})])
    L["Lon22 41000 dis"] = (2022, "LONDON", [([grown(41000), kid(20090505, 2022, 10000, is_disabled_for_benefits=True, **D)], {})])
    L["Lon23 student UC no cc"] = (2023, "LONDON", [([grown(16500, **STU), kid(20100505, 2023, 20000, **D)], dict(would_claim_uc_childcare=False))])
    L["Lon23 student UC no cc dis"] = (2023, "LONDON", [([grown(16500, **STU), kid(20100505, 2023, 20000, is_disabled_for_benefits=True, **D)], dict(would_claim_uc_childcare=False))])
    st = lambda *k: [grown(14000, **STU), *k]
    a13 = dict(kid(20130505, y, 5200), age=13)
    L["stu a13 none"] = (y, "LONDON", [(st(a13), NO)])
    L["stu a13 DLA"] = (y, "LONDON", [(st(dict(a13, **D)), NO)])
    L["stu a13 DLA q0"] = (y, "LONDON", [(st(dict(a13, **D)), {**NO, Q: 0})])
    L["stu a13 DLA no tfc"] = (y, "LONDON", [(st(dict(a13, **D)), {**NO, "would_claim_tfc": False})])
    L["stu a13 dis q1"] = (y, "LONDON", [(st(dict(a13, is_disabled_for_benefits=True)), {**NO, Q: 1})])
    L["stu a13 dis"] = (y, "LONDON", [(st(dict(a13, is_disabled_for_benefits=True)), NO)])
    L["stu a11"] = (y, "LONDON", [(st(kid(20150505, y, 5200)), NO)])
    L["stu a5+a13 q2"] = (y, "LONDON", [(st(kid(20210201, y, 5200), a13), {**NO, Q: 2})])
    L["stu a5+a13"] = (y, "LONDON", [(st(kid(20210201, y, 5200), a13), NO)])
    L["stu a5"] = (y, "LONDON", [(st(kid(20210201, y, 5200)), NO)])
    L["2017 a8 DLA+a10"] = (2017, "LONDON", [([grown(60000), kid(20090406, 2017, 6000, **D), kid(20070406, 2017, 6000)], NO)])
    L["born during 2026 q2"] = (y, "LONDON", [([grown(60000), kid(20200505, y, 6000)], {**NO, Q: 2})])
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
    jobs = [("named", "None")] + [(str(y), str(q)) for y in (2022, 2023, 2026) for q in (None, 1, 2)]
    todo = [(j, w) for j in jobs for w in ("main", "new")]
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
        lines.append(f"{label}: " + "; ".join(f"{k[:22]} {a[f'{i}|{k}'].sum():.2f}>{b[f'{i}|{k}'].sum():.2f}" for k in show if k in moved or k == "household_net_income" or a[f"{i}|{k}"].sum() or b[f"{i}|{k}"].sum()))
    groups = defaultdict(list)
    for y, q in jobs[1:]:
        a, b = load(y, q, "main"), load(y, q, "new")
        homes = spread(int(y), None if q == "None" else int(q))
        ks = [k for k in a.files if k not in ("where", "household_net_income")]
        d = {k: b[k] - a[k] for k in ks}
        net = b["household_net_income"] - a["household_net_income"]
        n = 0
        for h, home in enumerate(homes):
            sign = " ".join(("+" if d[k][h] > 0 else "-") + k[:14] for k in ks if abs(d[k][h]) > 0.02)
            if sign or abs(net[h]) > 0.02:
                n += 1
                c = home[2]
                groups[("q" if q != "None" else "-", c["claims"], c["student"], sign)].append((net[h], y, q, c, {k[:9]: round(float(a[k][h])) for k in ("tax_free_childcare", "universal_credit", "childcare_grant")}, {k[:9]: round(float(b[k][h])) for k in ("tax_free_childcare", "universal_credit", "childcare_grant")}))
        lines.append(f"{y} {q}: {n} of {len(homes)} move, up {(net > .02).sum()} down {(net < -.02).sum()}")
    for g, v in sorted(groups.items(), key=lambda x: -len(x[1])):
        v.sort(key=lambda x: x[0])
        def s(i):
            c = v[i][3]
            return f"{v[i][0]:.0f} {v[i][1]}/{v[i][2]} {c['region'][:4]} c{c['couple']:d} {c['pay']} s{c['spend']} a{c['older']}{c['dis']} 2nd{c['second']:d} nocc{c['nocc']:d} r{c['rent']} {list(v[i][4].values())}>{list(v[i][5].values())}"
        tail = "" if len(v) == 1 else " || " + s(-1)
        dis = ",".join(sorted({f"{x[3]['older']}{x[3]['dis'][0]}" for x in v}))
        lines.append(f"{g[0]}{'UC' if g[1] else 'no'}{' stu' if g[2] else ''} {len(v)}x {g[3]} | {s(0)}{tail} | {dis}"[:395])
    pytest.fail("\n".join(lines[:85]), pytrace=False)


if __name__ == "__main__":
    worker(sys.argv[1], sys.argv[2], sys.argv[3])

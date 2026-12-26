"""Throwaway check; not for the pull request."""
import json, os, runpy, shutil, subprocess, sys
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent; ROOT = HERE.parents[1]; W = runpy.run_path(str(HERE / "zz_worker.txt")); ev = W["evaluate"]
Q = "tax_free_childcare_eligible_declaration_periods"; NUC = dict(would_claim_uc=False, uc_childcare_element=0.0)
STU = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True); MID = dict(dla_sc_category="MIDDLE")
def par(pay, age=39, **k): return dict(age=age, employment_income=float(pay), hours_worked=1_900, is_parent=True, is_claimant_or_partner=True, **k)
def kid(born, cost, y, **k): return dict(age=(y * 10000 + 1006 - born) // 10000, date_of_birth=born, childcare_expenses=float(cost), is_parent=False, is_claimant_or_partner=False, **k)
def H(reg, people, u=None, **k): return dict(home=dict(region=reg, **k), families=[[people, u or {}]])
def C():
    out = []
    a = lambda name, y, h: out.append((name, y, h))
    a("730", 2026, H("LONDON", [par(54_000), kid(20150505, 3_650, 2026, **MID)]))
    a("100", 2026, H("LONDON", [par(54_000), kid(20150505, 2_000, 2026)], {Q: 1}))
    a("54k q1 entered dis", 2026, H("LONDON", [par(54_000), kid(20130505, 10_000, 2026, is_disabled_for_benefits=True)], {Q: 1}))
    for q in (None, 1): a(f"stu 3650 q{q}", 2026, H("LONDON", [par(14_000, **STU), kid(20130505, 3_650 if q is None else 5_200, 2026, **MID)], dict(NUC, **({} if q is None else {Q: q}))))
    a("SC22", 2022, H("SCOTLAND", [par(60_000), kid(20110505, 20_000, 2022, **MID), kid(20160901, 20_000, 2022)]))
    a("SC26", 2026, H("SCOTLAND", [par(47_050), par(14_000, 37), kid(20200901, 12_000, 2026, dla_m_category="LOWER")]))
    for p in (41_000, 43_000): a(f"LON22 {p}", 2022, H("LONDON", [par(p), kid(20090505, 10_000, 2022, **MID)]))
    a("STU23", 2023, H("LONDON", [par(16_500, **STU), kid(20100505, 20_000, 2023, **MID)], dict(would_claim_uc_childcare=False)))
    for reg in ("LONDON", "WALES", "SCOTLAND"):
        for p in range(46_600, 47_401, 100): a(f"WHD {reg} {p}", 2026, H(reg, [par(p), kid(20130505, 10_000, 2026, **MID)]))
    for y in (2025, 2027, 2028, 2030): a(f"WHD {y} 47000", y, H("LONDON", [par(47_000), kid((y - 13) * 10000 + 505, 10_000, y, **MID)]))
    a("WHD entered dis, main", 2026, H("LONDON", [par(47_000), kid(20130505, 10_000, 2026, is_disabled_for_benefits=True)]))
    a("WHD child of 5", 2026, H("LONDON", [par(47_000), kid(20210505, 10_000, 2026, **MID)]))
    a("crit worker 2020", 2020, H("LONDON", [par(54_000), kid(20090405, 6_000, 2020)], {Q: 3}))
    return out
def test_cases(tmp_path):
    m = tmp_path / "main"; shutil.copytree(ROOT / "policyengine_uk", m / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for z in (HERE / "zz_main").rglob("*.txt"): shutil.copy(z, m / "policyengine_uk" / str(z.relative_to(HERE / "zz_main"))[:-4])
    for z in (HERE / "zz_main" / "GONE").read_text().split(): (m / "policyengine_uk" / z).unlink()
    for z in ROOT.glob("*.toml"): shutil.copy(z, m)
    shutil.copy(HERE / "zz_worker.txt", tmp_path / "w.py"); L = []; cs = C(); res = {}
    for y in sorted({c[1] for c in cs}):
        for ent in (False, True):
            hs = [c for c in cs if c[1] == y and (Q in c[2]["families"][0][1]) == ent]
            groups = {}
            for c in hs: groups.setdefault(tuple(sorted(c[2]["families"][0][1])), []).append(c)
            for g in groups.values():
                hh = [c[2] for c in g]; json.dump(hh, open(tmp_path / "h.json", "w"))
                r = subprocess.run([sys.executable, str(tmp_path / "w.py"), str(tmp_path / "h.json"), str(y), str(tmp_path / "m.npz")], cwd=m, env=dict(os.environ, PYTHONPATH=str(m)), capture_output=True, text=True); assert str(m) in r.stdout, r.stderr[-400:]
                M, N, CL = np.load(tmp_path / "m.npz"), ev(hh, y), ev(hh, y, False)
                for i, c in enumerate(g):
                    res[c[0]] = f"{c[0]} ({y}): " + " ".join(f"{k} {M[v][i]:.2f}>{N[v][i]:.2f}" + (f"[claim {CL[v][i]:.2f}]" if abs(CL[v][i] - N[v][i]) > .02 else "") for k, v in dict(net="household_net_income", hbai="hbai_household_net_income", tfc="tax_free_childcare", uc="universal_credit", grant="childcare_grant", whd="warm_home_discount", scp="scottish_child_payment", whp="winter_heating_payment", col="cost_of_living_means_tested_payment").items() if v in M.files and v in N and (M[v][i] or N[v][i] or CL[v][i]))
    pytest.fail("\n".join(x[i:i + 390] for x in (res[c[0]] for c in cs) for i in range(0, len(x), 390)), pytrace=False)

import importlib.util, shutil, subprocess, sys, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pytest
ROOT = Path(__file__).resolve().parents[2]

def test_table(tmp_path):
    old = tmp_path / "main"; old.mkdir()
    shutil.copytree(ROOT / "policyengine_uk", old / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__", "*.h5"))
    for f in (ROOT / "zz_main").rglob("*"):
        if f.is_file(): shutil.copy(f, old / f.relative_to(ROOT / "zz_main"))
    g = old / "policyengine_uk"
    (g / "variables/gov/social_security_scotland/carers_allowance_supplement.py").unlink()
    (g / "variables/gov/dwp/legacy_means_test_uncounted_benefit_income_tax.py").unlink()
    shutil.rmtree(g / "parameters/gov/social_security_scotland/carers_allowance_supplement")
    new = tmp_path / "new"; new.mkdir(); os.symlink(ROOT / "policyengine_uk", new / "policyengine_uk")
    shutil.copy(ROOT / "zz_reader_worker.py", tmp_path / "w.py")
    years = list(range(2015, 2031)); jobs = []
    for y in years:
        for s in ("main", "new"): jobs.append((s, y, "draw"))
    for y in (2020, 2025, 2027):
        for s in ("main", "new"): jobs.append((s, y, "all"))
    def go(j):
        s, y, m = j; o = tmp_path / f"{s}{y}{m}.npz"
        r = subprocess.run([sys.executable, "-W", "ignore", str(tmp_path / "w.py"), str(tmp_path / s), str(y), str(o), m], capture_output=True, text=True, cwd=tmp_path)
        return j, r.returncode, r.stderr[-300:].replace("\n", " / ")
    L = []
    with ThreadPoolExecutor(4) as ex:
        for j, rc, e in ex.map(go, jobs):
            if rc: L.append(f"CRASH {j} {e}")
    sys.path.insert(0, str(ROOT))
    ld = lambda s, y, m: np.load(tmp_path / f"{s}{y}{m}.npz", allow_pickle=False)
    src = (ROOT / "zz_reader_worker.py").read_text()
    def draw(y, n, seed):
        ns = {"__name__": "x"}; code = src.split("def situation")[0].split("NEW =")[1].split("\n", 2)[2]
        exec("import random\nyear=%d\n" % y + code, ns); return ns["homes"](n, seed)
    A = ["income_support", "jsa_income", "esa_income", "pension_credit", "housing_benefit", "tax_credits", "universal_credit", "council_tax_benefit", "child_benefit", "winter_fuel_allowance"]
    CAS = "carers_allowance_supplement"; D = []; 
    for y in years:
        try: a, b = ld("main", y, "draw"), ld("new", y, "draw")
        except Exception as e: L.append(f"{y} no file {e}"[:120]); continue
        hs = draw(y, 240, 77_000 + y); sc = np.array([h["country"] == "SCOTLAND" for _, h in hs])
        rows = []
        keys = [k[5:] for k in a.files if k.startswith("asis|")]
        # outside Scotland, in every scenario
        ns = [(t, v) for t in ("asis", "zero", "ref") for v in keys if np.abs(a[f"{t}|{v}"] - b[f"{t}|{v}"])[~sc].max() > .005]
        z = {v: np.abs(a["zero|" + v] - b["zero|" + v]).max().round(2) for v in keys if np.abs(a["zero|" + v] - b["zero|" + v]).max() > .02}
        cas = b["asis|" + CAS]; d = b["asis|household_net_income"] - a["asis|household_net_income"]
        dr = b["ref|household_net_income"] - a["ref|household_net_income"]
        noC = sc & (cas == 0) & (b["asis|scottish_carer_supplement"] == 0)
        nm = [v for v in keys if np.abs(a["asis|" + v] - b["asis|" + v])[noC].max() > .01]
        ident = np.abs(d - (cas - (b["asis|income_tax"] - a["asis|income_tax"]) + sum(b["asis|" + v] - a["asis|" + v] for v in A)))
        L.append(f"{y} scot {sc.sum()} CAS>0 {(cas>0).sum()} vals {sorted(set(cas.round(2)))[:4]} up {(d>.01).sum()} down {(d<-.01).sum()} max {d.max():.2f} min {d.min():.2f} | REF up {(dr>.01).sum()} down {(dr<-.01).sum()} {dr.max():.2f} {dr.min():.2f} | outsideScot {ns[:4]} | zero-entered diff {z} | no-supplement Scots moved {nm} | unexplained net {ident.max():.2f}"[:398])
        # effect of the supplements on awards, branch with v without
        for i in range(len(hs)):
            dd = {v: b["asis|" + v][i] - a["asis|" + v][i] for v in A}; ds = {v: b["asis|" + v][i] - b["zero|" + v][i] for v in A}
            dz = {v: b["zero|" + v][i] - a["zero|" + v][i] for v in A}
            if d[i] < -.01 or any(abs(x) > .02 for x in list(dd.values()) + list(dz.values())) or any(abs(ds[v]) > .02 for v in A):
                f = " + ".join(",".join("{}{}".format(p["age"], "".join(f"{q}{p[k]}" for k, q in (("care_hours", "c"), ("employment_income", "w"), ("self_employment_income", "t"), ("private_pension_income", "p"), ("state_pension", "s"), ("savings_interest_income", "i"), ("property_income", "r"), ("dividend_income", "d"), ("miscellaneous_income", "m"), ("esa_income_reported", "e"), ("esa_contrib_reported", "k")) if p.get(k))) for p in ps) + ("U" if bu["would_claim_uc"] else "L") for ps, bu in hs[i][0])
                sh = lambda q: " ".join(f"{v[:6]}{x:+.2f}" for v, x in q.items() if abs(x) > .02)
                D.append((y, d[i], f"{y}#{i} net{d[i]:+.2f} cas{cas[i]:.0f} scs{b['asis|scottish_carer_supplement'][i]:.0f} tax{b['asis|income_tax'][i]-a['asis|income_tax'][i]:+.2f} |v main {sh(dd)} |v none {sh(ds)} | {f}"[:398]))
    for y in (2020, 2025, 2027):
        try: a, b = ld("main", y, "all"), ld("new", y, "all")
        except Exception as e: L.append(f"all {y} {e}"[:120]); continue
        hs = draw(y, 70, 991_000 + y); sc = np.array([h["country"] == "SCOTLAND" for _, h in hs])
        ch = [v for v in a.files if v in b.files and v != "__bad" and a[v].shape == b[v].shape and np.nanmax(np.abs(a[v] - b[v])) > .01]
        L.append(f"ALLVARS {y} n {len(a.files)} bad {len(a['__bad'])},{len(b['__bad'])} outside {[v for v in ch if np.nanmax(np.abs(a[v]-b[v])[~sc])>.01]}")
        s = " ".join(f"{v}({np.nanmin(b[v]-a[v]):.0f},{np.nanmax(b[v]-a[v]):.0f})" for v in ch)
        L += [s[k:k+390] for k in range(0, len(s), 390)]
    D.sort(key=lambda t: t[1]); n = 74 - len(L); L.append(f"award or loss rows {len(D)}, by year {[(y, sum(t[0]==y for t in D)) for y in years]}")
    keep = D[: n // 2] + D[n // 2 :][:: max(1, -(-(len(D) - n // 2) // max(1, n - n // 2)))] if len(D) > n else D
    pytest.fail("\n".join(L + [t[2] for t in keep]), pytrace=False)

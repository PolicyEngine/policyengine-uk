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
    Y = (2019, 2022, 2025, 2027); jobs = [(s, y, "supplied") for y in Y for s in ("main", "new")] + [("new", y, "pens") for y in range(2018, 2026)] + [("new", y, "alone") for y in (2024, 2027)] + [(s, 2025, "facts") for s in ("main", "new")]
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
    s1 = [("main", 2025, "time"), ("new", 2025, "time"), ("main", 2025, "time"), ("new", 2025, "time")]
    for j in s1:
        _, rc, e = go(j)
        if rc: L.append(f"CRASH {j} {e}"); continue
        z = ld(*j); L.append(f"TIME {j[0]} {float(z['t']):.1f}s peak {float(z['m']):.2f} GB")
    for s_ in ("main", "new"):
        try: L += [f"{s_}: {x}"[:398] for x in ld(s_, 2025, "facts")["d"]]
        except Exception as e: L.append(str(e)[:200])
    for y in range(2018, 2026):
        try: z = ld("new", y, "pens"); L.append(f"PENS {y} carers {(z['cas']>0).sum()} max |tax on CAS - tax on equal pension| {np.abs(z['a']-z['b']).max():.3f}")
        except Exception as e: L.append(str(e)[:200])
    for y in (2024, 2027):
        try: d = ld("new", y, "alone")["d"]; L.append(f"ALONE {y} {len(d)} {list(d[:5])}"[:398])
        except Exception as e: L.append(str(e)[:200])
    AW = ["income_support", "jsa_income", "esa_income", "pension_credit", "housing_benefit", "tax_credits", "universal_credit", "council_tax_benefit"]
    for y in Y:
        try: a, b = ld("main", y, "supplied"), ld("new", y, "supplied")
        except Exception as e: L.append(str(e)[:200]); continue
        hs = draw(y, 170, 55_000 + y); sc = np.array([h["country"] == "SCOTLAND" for _, h in hs])
        for tag in ("paye", "pre", "leg", "both"):
            ks = [k.split("|")[2] for k in a.files if k.startswith(f"{tag}|asis|")]
            o = [v for v in ks for z in ("asis", "zero") if np.abs(a[f"{tag}|{z}|{v}"] - b[f"{tag}|{z}|{v}"])[~sc].max() > .01]
            z = {v: round(float(np.abs(a[f"{tag}|zero|{v}"] - b[f"{tag}|zero|{v}"]).max()), 2) for v in ks if np.abs(a[f"{tag}|zero|{v}"] - b[f"{tag}|zero|{v}"]).max() > .02}
            dn = b[f"{tag}|asis|household_net_income"] - a[f"{tag}|asis|household_net_income"]
            m = {v[:9]: [(int(i), round(float(x[i]), 2), round(float(w[i]), 2)) for x in [b[f"{tag}|asis|{v}"] - a[f"{tag}|asis|{v}"]] for w in [b[f"{tag}|asis|{v}"] - b[f"{tag}|zero|{v}"]] for i in np.flatnonzero(np.abs(x) > .02)[:4]] for v in AW}
            L.append(f"SUP {y} {tag} outside {o[:3]} zero-diff {z} net up {(dn>.01).sum()} down {(dn<-.01).sum()} [{dn.min():.2f},{dn.max():.2f}] awards(home, v main, v none) { {k: v for k, v in m.items() if v} }"[:398])
    pytest.fail("\n".join(L), pytrace=False)

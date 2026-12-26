"""Throwaway comparison of two trees. Not for merging."""
import os, pickle, time, subprocess, sys, pathlib
from collections import defaultdict
import numpy as np
import pytest
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parent.parent
MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"



def trees(t):
    m = t / "main"
    subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "origin", MAIN], cwd=ROOT, check=False)
    m.mkdir(); subprocess.run(f"git -C {ROOT} archive {MAIN} policyengine_uk | tar -x -C {m}", shell=True, check=True)
    return {"main": m, "new": ROOT}


def launch(t, tree, name, what, count, n):
    return subprocess.Popen([sys.executable, str(HERE / "zz_reader_driver.py"), str(t / f"{name}{what}.pkl"), what, str(count), str(n)], cwd=t, env={**os.environ, "PYTHONPATH": str(tree)}, stdout=subprocess.DEVNULL, stderr=open(t / f"{name}{what}.err", "w"))


def chop(lines): return "\n".join(x[i:i + 390] for x in lines for i in range(0, len(x), 390))


def gaps(a, b):
    for k in a:
        d = b[k] - a[k]
        for h in np.flatnonzero(np.abs(d) > 0.02): yield k[0], k[1], int(h), float(d[h])


def test_fixed(tmp_path):
    tr = trees(tmp_path); ps = [launch(tmp_path, tr[k], k, "fixed", 1, 1) for k in tr]
    for p in ps: p.wait()
    if not all((tmp_path / f"{k}fixed.pkl").exists() for k in tr): pytest.fail((tmp_path / "mainfixed.err").read_text()[-1500:], pytrace=False)
    M, N = (pickle.load(open(tmp_path / f"{k}fixed.pkl", "rb")) for k in tr)
    L = []
    for k in M["fixed"]:
        a, b = str(M["fixed"][k]), str(N["fixed"][k])
        L.append(f"[{k}] SAME {a}" if a == b else f"[{k}] MAIN {a} NEW {b}")
    pytest.fail(chop([x.replace("universal_credit", "uc").replace("household_net_income", "net").replace("cost_of_living_means_tested_payment", "col").replace("extended_childcare_entitlement", "ece").replace("lifetime_isa_withdrawal_charge", "chg").replace("uc_is_in_startup_period", "SU") for x in L]), pytrace=False)

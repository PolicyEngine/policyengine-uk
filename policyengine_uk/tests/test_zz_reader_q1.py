"""Throwaway table for a review: this commit against main. Not for merging."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

MAIN = "df7b86a87aa5a6c5848e5464753f21a9076cd83e"
ROOT = Path(__file__).resolve().parents[2]


def results(tmp):
    base = tmp / "main"
    if subprocess.run(["git", "cat-file", "-e", MAIN], cwd=ROOT).returncode:
        subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(base), MAIN], cwd=ROOT, check=True)
    worker = tmp / "worker.py"
    worker.write_text((ROOT / "policyengine_uk/tests/zz_q1_worker.py").read_text())
    jobs = []
    for name, tree in (("head", ROOT), ("main", base)):
        env = dict(os.environ, PYTHONPATH=str(tree))
        where = subprocess.run([sys.executable, "-c", "import policyengine_uk;print(policyengine_uk.__file__)"], cwd=tree, env=env, capture_output=True, text=True).stdout.strip()
        assert where.startswith(str(tree)), where
        jobs.append((name, subprocess.Popen([sys.executable, str(worker), str(tmp / name)], cwd=tree, env=env, stderr=subprocess.PIPE, text=True)))
    for name, job in jobs:
        err = job.communicate()[1]
        assert job.returncode == 0, name + err[-1500:]
    return [np.load(tmp / f"{n}.npz") for n in ("head", "main")] + [json.load(open(tmp / "head.json"))]


def test_table(tmp_path):
    head, main, notes = results(tmp_path)
    L = []
    H, C, B, BP = "housing_benefit_applicable_income", "council_tax_reduction_applicable_income", "basic_income", "housing_benefit_pre_benefit_cap"
    for key, (names, texts) in notes.items():
        counted, taxed = [x == "1" for x in key.split("|")[1:]]
        get = lambda d, v: d[f"{key}|{v}"]
        with_ = np.array(["w1" in n for n in names])
        twin = np.array([names.index(n.replace("w1", "w0")) for n in names])
        text = dict(zip([n for n in names if "w1" in n], texts))
        vs = [k.split("|", 3)[3] for k in head.files if k.startswith(key + "|")]
        nobi = [v for v in vs if not np.allclose(get(head, v)[~with_], get(main, v)[~with_], atol=0.005, rtol=0)]
        moved = {v[-28:]: int((abs(get(head, v) - get(main, v))[with_] > 0.005).sum()) for v in vs if (abs(get(head, v) - get(main, v))[with_] > 0.005).any()}
        L.append(f"## {key} families {with_.sum()} NOBI-moved {nobi} moved {moved}")
        bi = get(head, B)
        tax = get(head, "income_tax_before_winter_fuel_payment_charge") + get(head, "national_insurance")
        for v, extra in ((H, "housing_benefit_applicable_income_disregard"), (C, None), ("council_tax_reduction_working_age_applicable_income", None)):
            res = {}
            for nm, d in (("head", head), ("main", main)):
                got = get(d, v) - get(d, v)[twin]
                want = bi * counted
                if counted and taxed:
                    want = want - (tax - tax[twin])
                    if extra:
                        want = want - (get(d, extra) - get(d, extra)[twin])
                live = with_ & (bi != 0) & ((get(d, v) > 0.5) & (get(d, v)[twin] > 0.5) | (not counted))
                res[nm] = (got, want, live, live & (abs(got - want) > 0.02 + 1e-6 * abs(want)))
            L.append(f" {v[:44]} off: head {res['head'][3].sum()}/{res['head'][2].sum()} main {res['main'][3].sum()}/{res['main'][2].sum()}")
            shown = 0
            for i in np.flatnonzero(res["head"][3]):
                worse = abs(res["head"][0][i] - res["head"][1][i]) > abs(res["main"][0][i] - res["main"][1][i]) + 0.02
                if shown < (3 if v == H else 2) or worse:
                    shown += 1
                    if shown > 4: break
                    L.append(f"  {'WORSE ' if worse else ''}{names[i]} got {res['head'][0][i]:.2f} want {res['head'][1][i]:.2f} main {res['main'][0][i]:.2f} pc{get(head,'pension_credit')[i]:.0f} dev{get(head,'council_tax_reduction_devolved_working_age')[i]:.0f} {text[names[i]]}"[:330])
        for v in (BP, "council_tax_benefit"):
            d = (get(head, v) - get(main, v)) * with_
            pos = (d * (bi > 0)).max(), (d * (bi > 0)).min()
            L.append(f" {v[:22]} largest gain {d.max():.2f} loss {d.min():.2f}; payments>0 only {pos[0]:.2f} {pos[1]:.2f}")
    text = "\n".join(L)
    half = int(os.environ.get("Q1_HALF", 0))
    pytest.fail(text)

"""Throwaway comparison of three changes with main and the statutory sum. Not for merging."""

import base64
import json
import lzma
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import zz_j7_law as L

BASE = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
SHOW = {"working_tax_credit": "W", "child_tax_credit": "C", "household_net_income": "net", "cost_of_living_means_tested_payment": "colp",
        "tax_free_childcare": "tfc", "scottish_child_payment": "scp", "housing_benefit": "hb", "council_tax_benefit": "ctr", "best_start_foods": "bsf",
        "targeted_childcare_entitlement": "tce", "extended_childcare_entitlement": "ext", "winter_fuel_allowance": "wfa", "benefit_cap_reduction": "cap",
        "northern_ireland_benefit_cap_payment": "niwsp", "pension_credit": "pc", "tv_licence": "tv", "free_school_meals": "fsm", "best_start_grant": "bsg",
        "WTC_childcare_element": "ccel", "tax_credits_reduction": "red"}


def launch(root, tmp, name, jobs):
    a, b = tmp / f"{name}.in", tmp / f"{name}.out"
    a.write_text(json.dumps(jobs))
    env = {**os.environ, "PYTHONPATH": str(root), "OMP_NUM_THREADS": "1"}
    return b, subprocess.Popen([sys.executable, str(HERE / "zz_j7_worker.py"), str(HERE), str(root), str(a), str(b)],
                               cwd=str(tmp), env=env, stdout=subprocess.DEVNULL, stderr=open(tmp / f"{name}.err", "w")), name


def everything(tmp, work):
    res, queue, live = {}, list(work), []
    while queue or live:
        while queue and len(live) < 4:
            live.append(launch(queue[0][0], tmp, queue[0][1], queue[0][2]))
            queue.pop(0)
        out, p, name = live.pop(0)
        p.wait()
        res[name] = json.loads(out.read_text()) if out.exists() else {"error": (tmp / f"{name}.err").read_text()[-300:]}
    return res


def test_all():
    tmp = Path(tempfile.mkdtemp())
    head = HERE.parents[1]
    main = tmp / "main"
    subprocess.run(["git", "-C", str(head), "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", BASE], check=True)
    subprocess.run(["git", "-C", str(head), "worktree", "add", "--detach", str(main), BASE], check=True, capture_output=True)
    part1 = tmp / "part1"
    one = "4570c81e6d96acaf59f906d7d348034ef94a8e2f"
    subprocess.run(["git", "-C", str(head), "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", one], check=True)
    subprocess.run(["git", "-C", str(head), "worktree", "add", "--detach", str(part1), one], check=True, capture_output=True)
    keys = {f"d{y}": dict(kind="draw", y=y, n=400, seed=51, entered=False) for y in range(2015, 2031)}
    keys |= {f"e{y}": dict(kind="edge", y=y, n=60, seed=52, entered=False) for y in (2017, 2023)}
    work = [(r, f"{s}{q}", {k: v for i, (k, v) in enumerate(keys.items()) if i % 2 == q}) for s, r in (("m", main), ("p", part1), ("h", head)) for q in range(2)]
    res = everything(tmp, work)
    lines = []
    for k in keys:
        m, a, h = (next((res[f"{s}{q}"][k] for q in range(2) if k in res[f"{s}{q}"]), res[f"{s}0"]) for s in "mph")
        if "error" in m or "error" in a or "error" in h:
            lines.append(f"{k} {str(m)[:100]} {str(a)[:100]} {str(h)[:100]}")
            continue
        lines.append(f"{k} part1=head {a == h}; main v head differ: " + " ".join(f"{SHOW[v]}:{sum(x != z for x, z in zip(m[v], h[v]))}" for v in m if m[v] != h[v]))
    pytest.fail("\n".join(lines), pytrace=False)

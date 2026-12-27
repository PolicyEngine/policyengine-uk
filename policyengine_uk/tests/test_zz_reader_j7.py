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
from zz_j7_probes import P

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
    part = os.environ.get("J7", "probes")
    lines = []
    sides = (("m", main), ("h", head))
    names = sorted(P)
    work = [(root, f"{s}{q}", {k: P[k] for k in names[q::2]}) for s, root in sides for q in range(2)]
    res = everything(tmp, work)
    for k in names:
        m, h = ({**res[f"{s}0"], **res[f"{s}1"]}.get(k, res[f"{s}0"].get("error")) for s in "mh")
        if not isinstance(m, dict) or not isinstance(h, dict) or "error" in m or "error" in h:
            lines.append(f"{k}: {m} | {h}"[:380])
            continue
        lines.append(f"{k}: " + " ".join(f"{t}={m[v]:.2f}" + ("" if m[v] == h[v] else f">{h[v]:.2f}") for v, t in SHOW.items() if m[v] or h[v]))
    lines = [x.replace("000000001", "") for x in lines]
    text = base64.b85encode(lzma.compress("\n".join(lines).encode())).decode()
    pytest.fail("\n".join(f"Z{i // 380:03d} {text[i:i + 380]}" for i in range(0, len(text), 380)), pytrace=False)

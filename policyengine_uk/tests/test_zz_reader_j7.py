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
    lines, work, dump = [], [], {}
    jobs = [("draw", y, 420, 11) for y in range(2015, 2025)] + [("edge", y, 130, 12) for y in (2019, 2022, 2023, 2024)]
    keys = {f"{k}{y}": dict(kind=k, y=y, n=n, seed=s) for k, y, n, s in jobs}
    for q in range(4):
        part = {k: v for i, (k, v) in enumerate(keys.items()) if i % 4 == q}
        work.append((main, f"m{q}", {k: {**v, "entered": False} for k, v in part.items()}))
        work.append((head, f"h{q}", {k: {**v, "entered": False} for k, v in part.items()}))
        work.append((head, f"e{q}", {k: {**v, "entered": True} for k, v in part.items()}))
    res = everything(tmp, work)
    side = {s: {k: v for q in range(4) for k, v in res[f"{s}{q}"].items()} for s in "mhe"}
    worst = []
    for k, job in keys.items():
        fams = getattr(L, job["kind"])(job["y"], job["n"], job["seed"])
        m, h, e = (side[s].get(k) for s in "mhe")
        if not all(isinstance(x, dict) and "error" not in x for x in (m, h, e)):
            lines.append(f"{k} ERR {[side[s].get(k, side[s].get('error')) if not isinstance(side[s].get(k), dict) or 'error' in side[s].get(k) else 'ok' for s in 'mhe']}"[:380])
            continue
        rows = []
        for i, f in enumerate(fams):
            (w, c), had = L.lawful(f)
            tc = [x["working_tax_credit"][i] + x["child_tax_credit"][i] for x in (m, h, e)]
            net = [x["household_net_income"][i] for x in (m, h, e)]
            col = [x["cost_of_living_means_tested_payment"][i] for x in (m, h, e)]
            want = 0
            if f["y"] == 2023:
                want = 30100 * had + 59900 * (w + c > 0)
            elif f["y"] == 2022:
                want = 65000 * (w >= 2600 or c >= 2600)
            rows.append([w + c, *(t - w - c for t in tc), net[0] - net[2], net[1] - net[2], *(x - want for x in col)])
            if tc[2] != w + c or col[2] != want:
                worst.append((1, f"OFFLAW {k} {i} tc {tc} law {w},{c} colp {col} want {want} {f}"))
            g = abs(net[1] - net[2]) - abs(net[0] - net[2])
            if g > 1200 or (job["kind"] == "edge" and g > 1):
                parts = {t: [x[v][i] / 100 for x in (m, h, e)] for v, t in SHOW.items() if len({x[v][i] for x in (m, h, e)}) > 1}
                worst.append((-g, f"FUR {k} {i} by {g/100:.2f} cur {f['cur']/100} prev {f['prev']/100} {f['region'][:5]} {f['hours']} cc{sum(f['charge'])/100} had{int(had)} {json.dumps(parts)}".replace(" ", "").replace('"', "")))
        dump[k] = rows
        for name, a, b in (("entered none", 1, 2), ("entered all ", 1, 3)):
            pass
        n = lambda t: sum(map(t, rows))
        lines.append(f"{k} n{len(rows)} law>0:{n(lambda r: r[0] > 0)} tc wrong on main {n(lambda r: abs(r[1]) > 1)}; none entered: right {n(lambda r: abs(r[1]) > 1 and abs(r[2]) <= 1)} nearer {n(lambda r: abs(r[2]) < abs(r[1]) - 1)} further {n(lambda r: abs(r[2]) > abs(r[1]) + 1)}; entered: right {n(lambda r: abs(r[1]) > 1 and abs(r[3]) <= 1)} further {n(lambda r: abs(r[3]) > abs(r[1]) + 1)} | net none: nearer {n(lambda r: abs(r[5]) < abs(r[4]) - 1)} further {n(lambda r: abs(r[5]) > abs(r[4]) + 1)}")
    worst.sort()
    lines += [w[1][:420] for w in worst if w[0] == 1][:10] + [w[1][:420] for w in worst if w[0] < 0][:60]
    lines.append("DUMP " + json.dumps(dump, separators=(",", ":")))
    text = base64.b85encode(lzma.compress("\n".join(lines).encode())).decode()
    out = [f"Z{i // 380:03d} {text[i:i + 380]}" for i in range(0, len(text), 380)]
    if len(out) > 84:
        text = base64.b85encode(lzma.compress("\n".join(lines[:-1]).encode())).decode()
        out = [f"DUMPLESS {len(out)}"] + [f"Z{i // 380:03d} {text[i:i + 380]}" for i in range(0, len(text), 380)]
    pytest.fail("\n".join(out), pytrace=False)

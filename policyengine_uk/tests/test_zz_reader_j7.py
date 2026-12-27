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
    jobs = [("draw", y, 420, 11) for y in range(2015, 2025)] + [("draw", y, 421 + z, 20 + z) for y in (2022, 2023, 2024) for z in range(6)]
    keys = {f"{k}{y}_{s}": dict(kind=k, y=y, n=n, seed=s) for k, y, n, s in jobs}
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
            if g > 1200000 or (job["kind"] == "edge" and g > 1):
                parts = {t: [x[v][i] / 100 for x in (m, h, e)] for v, t in SHOW.items() if len({x[v][i] for x in (m, h, e)}) > 1}
                worst.append((-g, f"FUR {k} {i} by {g/100:.2f} cur {f['cur']/100} prev {f['prev']/100} {f['region'][:5]} {f['hours']} cc{sum(f['charge'])/100} had{int(had)} {json.dumps(parts)}".replace(" ", "").replace('"', "")))
        dump[k] = rows
        for name, a, b in (("entered none", 1, 2), ("entered all ", 1, 3)):
            pass
        n = lambda t: sum(map(t, rows))
        lines.append(f"{k} n{len(rows)} law>0:{n(lambda r: r[0] > 0)} tc wrong on main {n(lambda r: abs(r[1]) > 1)}; none entered: right {n(lambda r: abs(r[1]) > 1 and abs(r[2]) <= 1)} nearer {n(lambda r: abs(r[2]) < abs(r[1]) - 1)} further {n(lambda r: abs(r[2]) > abs(r[1]) + 1)}; entered: right {n(lambda r: abs(r[1]) > 1 and abs(r[3]) <= 1)} further {n(lambda r: abs(r[3]) > abs(r[1]) + 1)} | net none: nearer {n(lambda r: abs(r[5]) < abs(r[4]) - 1)} further {n(lambda r: abs(r[5]) > abs(r[4]) + 1)}")
    allrows = [(k, i, r, f) for k, job in keys.items() if k in dump for i, (r, f) in enumerate(zip(dump[k], getattr(L, job["kind"])(job["y"], job["n"], job["seed"])))]
    for label, test in (("years 2015-24", lambda k: k.endswith("_11")), ("2022-24 more", lambda k: not k.endswith("_11"))):
        rows = [x for x in allrows if test(x[0])]
        for what, a, b in (("tax credits", 1, 2), ("net income", 4, 5)):
            d = [(abs(r[a]) - abs(r[b]), r, f, k, i) for k, i, r, f in rows]
            near, far = [x for x in d if x[0] > 1], [x for x in d if x[0] < -1]
            fell = lambda xs: [sum(1 for x in xs if t(x[2])) for t in (lambda f: f["prev"] > f["cur"], lambda f: f["prev"] == f["cur"], lambda f: f["prev"] < f["cur"])]
            right = [x for x in near if abs(x[1][b]) <= 1]
            lines.append(f"SUM {label} {what}: n {len(d)} wrong on main {sum(abs(x[1][a]) > 1 for x in d)} nearer {len(near)} sum {sum(x[0] for x in near)/100:.2f} (lastyear higher/same/lower {fell(near)}) come right {len(right)} {fell(right)} further {len(far)} sum {-sum(x[0] for x in far)/100:.2f} {fell(far)} max nearer {max(x[0] for x in d)/100} max further {-min(x[0] for x in d)/100}; further by over 11: {sum(x[0] < -1100 for x in far)}, over 26: {sum(x[0] < -2600 for x in far)}, over 100: {sum(x[0] < -10000 for x in far)}")
            for x in sorted(far, key=lambda x: x[0])[:5]:
                f = x[2]
                lines.append(f"  far {x[3]} {x[4]} {-x[0]/100} law {x[1][0]/100} main-law {x[1][a]/100} branch-law {x[1][b]/100} cur {f['cur']/100} prev {f['prev']/100} {f['hours']} births {f['births']} cc {f['charge']} rent {f['rent']/100} {f['region']}")
        c = [r for k, i, r, f in rows if f["y"] == 2023]
        lines.append(f"  colp 2023 {label}: n {len(c)} wrong main {sum(r[6] != 0 for r in c)} none entered: right {sum(r[6] != 0 and r[7] == 0 for r in c)} nearer {sum(abs(r[7]) < abs(r[6]) for r in c)} further {sum(abs(r[7]) > abs(r[6]) for r in c)}; entered wrong {sum(r[8] != 0 for r in c)}; pay 900 law 599 {sum(r[7] == 30100 for r in c)} pay 0 law 301 {sum(r[7] == -30100 for r in c)}")
    for rep in range(4):
        t = {}
        for s, root in (("m", main), ("h", head)):
            r = everything(tmp, [(root, f"t{s}{rep}", {"a": dict(kind="time", y=2023, n=60, seed=3, entered=False), "b": dict(kind="time", y=2023, n=2500, seed=4, entered=False), "c": dict(kind="time", y=2023, n=2500, seed=5, entered=False)})])
            t[s] = r[f"t{s}{rep}"]
        lines.append(f"TIME {rep} main {t['m']} head {t['h']}")
    from zz_j7_probes import ad, second, home, COUNCIL, PREV, FEB
    q = {}
    for h in (10, 16, 20):
        q[f"hb_age5_h{h}"] = home(2024, [ad(16000, h, 1, housing_benefit_reported=1), {"age": 5}], rent=9200, **COUNCIL)
    q["hb_age5_noW"] = home(2024, [ad(16000, 16, 0, housing_benefit_reported=1), {"age": 5}], rent=9200, **COUNCIL)
    for t, u in (("", {}), ("+no", {FEB: "HAD_NO_AWARD"}), ("+fell", {PREV: 60000})):
        q[f"six{t}"] = home(2023, [ad(16000, 16, 1), second(0, 0), *[{"age": a} for a in (14, 13, 12, 11, 10, 3)]], {"tax_credits_current_year_income": 58500.0, **u}, region="SCOTLAND")
    q["gift_dob"] = home(2024, [ad(13750, 20, 1, gift_aid=160), {"age": 2, "date_of_birth": 20220115}], {PREV: 17500})
    q["tv_statepension"] = home(2024, [ad(0, 30, 1, 0, age=77, private_pension_income=1888, state_pension_reported=6000, pension_credit_reported=1)])
    for pen in (7888, 7889, 7891):
        q[f"tv_{pen}"] = home(2024, [ad(0, 30, 1, 0, age=77, private_pension_income=pen, pension_credit_reported=1)])
    r = everything(tmp, [(main, "qm", q), (head, "qh", q)])
    for k in q:
        m, h = r["qm"].get(k, r["qm"]), r["qh"].get(k, r["qh"])
        lines.append(f"Q {k}: " + (" ".join(f"{t}={m[v]:.3f}" + ("" if m[v] == h[v] else f">{h[v]:.3f}") for v, t in SHOW.items() if m.get(v) or h.get(v)) if "error" not in m and "error" not in h else f"{m} {h}"[:300]))
    worst.sort()
    lines += [w[1][:420] for w in worst if w[0] == 1][:10] + [w[1][:420] for w in worst if w[0] < 0][:12]
    lines.append("END")
    text = base64.b85encode(lzma.compress("\n".join(lines).encode())).decode()
    out = [f"Z{i // 380:03d} {text[i:i + 380]}" for i in range(0, len(text), 380)]
    if len(out) > 84:
        text = base64.b85encode(lzma.compress("\n".join(lines[:-1]).encode())).decode()
        out = [f"DUMPLESS {len(out)}"] + [f"Z{i // 380:03d} {text[i:i + 380]}" for i in range(0, len(text), 380)]
    pytest.fail("\n".join(out), pytrace=False)

"""Throwaway: time and memory of several versions on one machine, one after the other, on made-up homes."""
import hashlib, os, resource, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve()
PLAN = [("change","drawnone"),("new","drawnone"),("without","drawnone"),("new","drawpension"),("change","drawpension"),("without","drawpension"),("new","drawnone"),("change","drawnone")]
SHAS = {"without": "f6502a2d202b3cc32a5e50c56f0922dae7393b06", "change": "71b1174a334dcfad66cd804ba06c5e865ccf4a83"}
Y = 2025


def simulation(kind):
    count = 1 if kind.endswith("1") else 30; kind = kind.rstrip("1")
    sys.path.insert(0, str(HERE.parent))
    if kind.startswith("draw"):
        import test_zz_same as same
        globals()["Y"] = 2019
        return same.build(2019, same.draw(2019)[:100], kind[4:])
    if kind.startswith("home"):
        import test_zz_deep_q3 as deep
        return deep.build(deep.CUT if "cut" in kind else None)
    if kind in ("few", "all"):
        import test_zz_cost
        return test_zz_cost.build("none", kind, 1500 if count > 1 else 50)
    import numpy as np, test_zz_same as same
    same.N = 400
    homes = same.draw(Y)
    rng = np.random.default_rng(21)
    for home in homes:
        for unit, _, _ in home["units"]:
            for d in unit:
                if "gift_aid" in d:
                    d["gift_aid"] = round(d["gift_aid"] * 0.3, 2) if rng.random() < 0.15 else 0.0
    situation = {}
    original = same.Simulation
    same.Simulation = lambda situation, reform: situation
    sit = same.build(Y, homes, "none")
    same.Simulation = original
    for p in sit["people"].values(): p.setdefault("savings_interest_income", {Y: 0.0})
    if count > 1: sit["axes"] = [[dict(name="savings_interest_income", period=Y, index=0, min=0, max=900, count=count)]]
    return original(situation=sit)


def work(kind):
    import numpy as np, policyengine_uk
    sys.setrecursionlimit(5000)
    sim = simulation(kind)
    n = sim.populations["person"].count
    gives = int((np.asarray(sim.calculate("gift_aid", Y)) > 0).sum())
    if os.environ.get("COUNTING"):
        import base64, json, zlib, pytest, test_zz_cost
        patch = pytest.MonkeyPatch(); runs, made, charge, snap = test_zz_cost.watch(patch)
        t = time.time(); v = [np.asarray(sim.calculate(x, Y)) for x in ("gov_balance", "household_net_income")]; t = time.time() - t
        bits = hashlib.sha256(b"".join(a.tobytes() for a in v)).hexdigest()[:10]
        data = dict(runs=[[*k, *v] for k, v in runs.items()], made=[[k, *v] for k, v in made.items()], charge=charge, snap=snap)
        print(f"{n} people|{bits}|run {t:.1f}s|formulas {sum(r[0] for r in runs.values())}|branches {sum(m[0] for m in made.values())}|DATA " + base64.b64encode(zlib.compress(json.dumps(data).encode(), 9)).decode())
        return
    made = [0]
    new = type(sim)._new_branch
    def count(self, name, **k):
        made[0] += 1
        return new(self, name, **k)
    type(sim)._new_branch = count
    t, c = time.time(), time.process_time()
    v = [np.asarray(sim.calculate(x, Y)) for x in (("gov_balance",) if kind.startswith("home") else ("gov_balance", "household_net_income"))]
    t, c = time.time() - t, time.process_time() - c
    bits = hashlib.sha256(b"".join(a.tobytes() for a in v)).hexdigest()[:10]
    charged = int((np.asarray(sim.calculate("gift_aid_charge", Y)) > 0).sum()) if "gift_aid_charge" in sim.tax_benefit_system.variables else 0
    print(f"{n} people, {gives} give, {charged} charged|{bits}|run {t:.1f}s|cpu {c:.1f}s|peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB|branches {made[0]}|{Path(policyengine_uk.__file__).parents[1].name}")


def test_time():
    import pytest
    t0, lines = time.time(), []
    for name, sha in SHAS.items():
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", sha], check=True)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", f"/tmp/{name}", sha], check=True)
    for version, kind in PLAN:
        if time.time() - t0 > 960:
            lines.append(f"TIME|{version}|{kind}|no time left"); continue
        tree = str(HERE.parents[2]) if version == "new" else f"/tmp/{version}"
        r = subprocess.run([sys.executable, "-W", "ignore", str(HERE), kind], env={**os.environ, "PYTHONPATH": tree, "COUNTING": "1" if kind.endswith("1") else ""}, cwd="/tmp", capture_output=True, text=True)
        lines.append(f"TIME|{version}|{kind}|{(r.stdout.strip() or r.stderr[-300:])}")
    pytest.fail("\n".join(lines), pytrace=False)


if __name__ == "__main__":
    work(sys.argv[1])

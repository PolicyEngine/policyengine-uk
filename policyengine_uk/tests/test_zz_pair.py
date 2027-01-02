"""Times two versions in turn on one machine; fails on purpose so the numbers show."""
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

BASE = "ea524a53956f3f9879ffe151dc0c9bace93de285"
WORKER = 'import json, random, statistics, sys, time\nfrom policyengine_uk import Simulation\nimport policyengine_uk\n\nY = 2026\n\n\ndef draw(n, seed=3013):\n    r = random.Random(seed)\n    people, units, homes = {}, {}, {}\n    for i in range(n):\n        old, couple = r.random() < 0.2, r.random() < 0.5\n        names = []\n        for j in range(2 if couple else 1):\n            p = f"p{i}_{j}"\n            names.append(p)\n            age = r.randint(67, 90) if old else r.randint(20, 64)\n            f = {"age": age}\n            if old:\n                f["state_pension"] = r.choice([9_000, 11_500, 12_547])\n                f["private_pension_income"] = r.choice([0, 0, 4_000, 9_000, 20_000])\n                f["savings_interest_income"] = r.choice([0, 0, 200, 1_500])\n                f["dividend_income"] = r.choice([0, 0, 0, 2_000])\n                f["employment_income"] = r.choice([0] * 9 + [6_000])\n            else:\n                f["employment_income"] = r.choice([0, 9_000, 24_000, 38_000, 70_000])\n            people[p] = {k: {Y: v} for k, v in f.items()}\n        units[f"b{i}"] = {"members": names}\n        homes[f"h{i}"] = {\n            "members": names,\n            "council_tax": {Y: 2_000},\n            "rent": {Y: r.choice([0, 7_000])},\n            "region": {Y: r.choice(["LONDON", "WALES", "SCOTLAND", "NORTH_EAST"])},\n        }\n    return {"people": people, "benunits": units, "households": homes}\n\n\ndef single(age, **facts):\n    return {\n        "people": {"a": {"age": {Y: age}, **{k: {Y: v} for k, v in facts.items()}}},\n        "benunits": {"b": {"members": ["a"]}},\n        "households": {"h": {"members": ["a"], "council_tax": {Y: 2_000}}},\n    }\n\n\n\n\ndef timed(situation, runs):\n    built = Simulation(situation=situation)\n    out = []\n    for _ in range(runs):\n        sim = built.clone()\n        start = time.process_time()\n        sim.calculate("household_net_income", Y)\n        out.append(round(time.process_time() - start, 3))\n    return out\n\n\nhomes = {\n    "worker": single(40, employment_income=30_000),\n    "pension": single(72, state_pension=12_547),\n    "interest": single(72, state_pension=12_547, savings_interest_income=1_500),\n    "pay+interest": single(\n        72, state_pension=12_547, savings_interest_income=1_500, employment_income=6_000\n    ),\n}\ntimed(homes["worker"], 2)\nres = {k: timed(v, 7) for k, v in homes.items()}\nfor n in (5_000, 25_000):\n    res[str(n)] = timed(draw(n), 4)\nprint("RESULT " + json.dumps({"from": policyengine_uk.__file__, "times": res}))\n'


def test_pair(tmp_path):
    here = Path(__file__).resolve().parents[2]
    git = ["git", "-C", str(here)]
    subprocess.run([*git, "fetch", "-q", "--depth", "1", "origin", BASE], check=True)
    base = tmp_path / "base"
    subprocess.run([*git, "worktree", "add", "-q", "--detach", str(base), BASE], check=True)
    script = tmp_path / "worker.py"
    script.write_text(WORKER)
    got = {"main": [], "branch": []}
    for name in ("main", "branch", "branch", "main"):
        tree = base if name == "main" else here
        env = {**os.environ, "PYTHONPATH": str(tree)}
        run = subprocess.run(
            [sys.executable, str(script)], cwd=tmp_path, env=env, capture_output=True, text=True
        )
        lines = [x for x in run.stdout.splitlines() if x.startswith("RESULT ")]
        assert lines, run.stderr[-1500:]
        found = json.loads(lines[0][7:])
        assert found["from"].startswith(str(tree)), found["from"]
        got[name].append(found["times"])
        print(name, lines[0], flush=True)
    rows = []
    for key in got["main"][0]:
        m, b = (
            statistics.median([x for t in got[v] for x in t[key]]) for v in ("main", "branch")
        )
        rows.append(f"{key}: {m:.3f} -> {b:.3f} = {100 * (b / m - 1):+.1f}%")
    raise AssertionError("PAIR " + " | ".join(rows))

"""Throwaway timing of three commits, one process at a time."""
import json, os, statistics, subprocess, sys, tempfile
from pathlib import Path

import pytest

COMMITS = {
    "main": "3099b82e2318560c8c168aa53ed5e04f21f2e03b",
    "before": "4520b43c2a506f53f49f73548807bd97db895f0c",
    "head": "0bd9ff90ce86342c77ee0329d561082786f92a16",
}
CHILD = r'''
import json, random, resource, sys, time
from policyengine_uk import Simulation
def homes(year, n, scots):
    r = random.Random(year); people, bus, hhs = {}, {}, {}
    at = lambda d: {k: {year: v} for k, v in d.items()}
    for i in range(n):
        names = []
        for j in range(r.choice([1, 2, 2])):
            old = r.random() < .3
            people[f"p{i}_{j}"] = at({"age": r.choice([67, 72, 80]) if old else r.randint(18, 64), "care_hours": 40 if j == 0 and r.random() < .4 else 0,
                "employment_income": 0 if old else r.choice([0, 0, 6000, 12000, 30000, 60000]), "private_pension_income": r.choice([0, 5000, 15000]) if old else 0,
                "state_pension": r.choice([0, 4000, 9000]) if old else 0, "savings_interest_income": r.choice([0, 0, 500, 3000]), "self_employment_income": r.choice([0] * 9 + [8000])})
            names.append(f"p{i}_{j}")
        bus[f"b{i}"] = {"members": names, **at({"would_claim_uc": r.random() < .5})}
        nation = "SCOTLAND" if r.random() < scots else r.choice(["ENGLAND", "WALES", "NORTHERN_IRELAND"])
        hhs[f"h{i}"] = {"members": names, **at({"country": nation, "rent": 7000, "tenure_type": r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY"]), "council_tax": 1500})}
    return {"people": people, "benunits": bus, "households": hhs}
Simulation(situation=homes(2025, 20, .5)).calculate("household_net_income", 2025)
out = {}
for year, scots in ((2018, .25), (2022, .25), (2025, .25), (2025, .09), (2025, 0), (2025, 1), (2027, .25)):
    s = Simulation(situation=homes(year, 1500, scots))
    t = time.perf_counter(); total = float(s.calculate("household_net_income", year).sum())
    out[f"{year} Scots {scots}"] = (round(time.perf_counter() - t, 2), round(total, 1), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)
    del s
print("@@" + json.dumps(out))
'''


def test_time():
    top = Path(tempfile.mkdtemp())
    (top / "child.py").write_text(CHILD)
    for name, sha in COMMITS.items():
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", sha], check=True)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(top / name), sha], check=True)
    res = {n: [] for n in COMMITS}
    for turn in range(3):
        for name in list(COMMITS)[turn:] + list(COMMITS)[:turn]:
            r = subprocess.run([sys.executable, str(top / "child.py")], cwd=top, env={**os.environ, "PYTHONPATH": str(top / name)}, capture_output=True, text=True)
            if r.returncode: pytest.fail(name + r.stderr[-2000:])
            res[name].append(json.loads(r.stdout.split("@@")[1]))
    lines = []
    for key in res["main"][0]:
        lines.append(key + ": " + "; ".join(f"{n} {statistics.median(x[key][0] for x in v)} s {[x[key][0] for x in v]} peak {max(x[key][2] for x in v)} MB" for n, v in res.items()) + f"; same total before/head {res['before'][0][key][1] == res['head'][0][key][1]}")
    pytest.fail("\n" + "\n".join(lines))

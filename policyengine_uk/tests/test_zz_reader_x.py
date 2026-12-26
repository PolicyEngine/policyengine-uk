"""Throwaway comparison of main with this commit. Not for merging."""

import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
HERE = Path(__file__).resolve().parents[2]
W = Path(__file__).parent / "zz_reader_x_worker.py"
sys.path.insert(0, str(W.parent))
N = 105
AMOUNT = {2019: 300, 2020: 305.10, 2021: 308.15, 2022: 326.65, 2023: 359.65, 2024: 383.75, 2025: 390.25, 2026: 405.10}


def both(tmp, years):
    old = tmp / "main"
    subprocess.run(["git", "init", "-q", str(old)], check=True)
    subprocess.run(["git", "-C", str(old), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], check=True)
    subprocess.run(["git", "-C", str(old), "checkout", "-q", "FETCH_HEAD"], check=True)
    got, procs = [], []
    for name, tree in (("old", old), ("new", HERE)):
        out = tmp / f"{name}.npz"
        procs.append((out, tree, subprocess.Popen([sys.executable, str(W), str(out), ",".join(map(str, years)), str(N)], cwd=tree, env=dict(os.environ, PYTHONPATH=str(tree)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    for out, tree, p in procs:
        log = p.communicate()[0]
        assert p.returncode == 0, log[-3000:]
        assert str(tree) in log, log[:500]
        got.append(dict(np.load(out)))
    return got


@pytest.mark.parametrize("years", [(2018, 2019), (2021, 2023), (2024, 2025), (2026,), (2020, 2028)])
def test_compare(tmp_path, years):
    import zz_reader_x_worker as w

    old, new = both(tmp_path, years)
    lines = []
    for key in sorted({k.rsplit("|", 1)[0] for k in new}):
        ys, reform = key.split("|")
        year = int(ys)
        homes, regions = w.everyone(year, N)
        people = [(h, b, m) for h, (k, bens) in enumerate(homes) for b, mem in enumerate(bens) for m in range(len(mem))]
        units = [(h, b) for h, (k, bens) in enumerate(homes) for b in range(len(bens))]
        f = lambda p: homes[p[0]][1][p[1]][p[2]]
        g = lambda v: new[f"{key}|{v}"]
        o = lambda v: old[f"{key}|{v}"]
        amount = AMOUNT.get(year, 0) if year <= 2026 else float(np.max(g("young_carer_grant")))
        limit = 20 if year >= 2025 else 19
        ent = g("is_entitled_to_carer_benefit") > 0
        want = np.array([amount if regions[p[0]] == "SCOTLAND" and year >= 2019 and 16 <= f(p)["age"] < limit and f(p)["care_hours"] >= 16 and f(p)["cares_for_severely_disabled_person"] and not e else 0 for p, e in zip(people, ent)])
        grant = g("young_carer_grant")
        diff = np.flatnonzero(abs(want - grant) > 0.02)
        by_home = np.zeros(len(homes))
        for p, x in zip(people, grant):
            by_home[p[0]] += x
        moved = []
        for v in [x for q in w.OUT.values() for x in q if x != "young_carer_grant"]:
            d = g(v) - o(v)
            if v in ("household_net_income", "hbai_household_net_income", "household_benefits", "hbai_benefits", "gov_spending"):
                d = d - by_home
            if v == "gov_balance":
                d = d + by_home
            if (abs(d) > 0.05).any():
                moved.append(f"{v}:{int((abs(d) > 0.05).sum())} {d.min():.1f}/{d.max():.1f}")
        kinds = Counter(homes[p[0]][0] for p, x in zip(people, grant) if x > 0)
        multi = Counter((homes[h][0], int(round(by_home[h] / amount))) for h in range(len(homes)) if amount and by_home[h] > amount * 1.5)
        lines.append(f"{key} n={len(people)} paid={int((grant > 0).sum())} at {grant.max():.2f} unlike_my_sum={len(diff)} unexplained={moved} kinds={dict(kinds)} two+={dict(multi)}"[:390])
        for i in list(diff)[:3]:
            same = [j for j, p in enumerate(people) if p[:2] == people[i][:2]]
            lines.append(f"   {homes[people[i][0]][0]} want {want[i]} got {grant[i]:.2f} || " + " || ".join(f"{f(people[j])['age']}y {f(people[j])['care_hours']}h dis{int(f(people[j])['cares_for_severely_disabled_person'])} claim{int(f(people[j])['would_claim_carers_allowance'])} ent{int(ent[j])} grant {grant[j]:.0f}" for j in same)[:330])
    pytest.fail("\n".join(lines), pytrace=False)

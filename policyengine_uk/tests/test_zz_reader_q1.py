"""Throwaway sweep for a review. Not for merging."""
import json, os, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[2]
MAIN = "e4b2d01583b283ab41b88f80e0455423a1857df0"


def test_sweep(tmp_path):
    w = tmp_path / "w.py"; w.write_text((ROOT / "policyengine_uk/tests/zz_q1_worker.py").read_text())
    d = tmp_path / "main"
    subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(d), MAIN], cwd=ROOT, check=True)
    jobs = {t: subprocess.Popen([sys.executable, str(w), str(tmp_path / (t + ".json"))], cwd=x, env=dict(os.environ, PYTHONPATH=str(x)), stderr=subprocess.PIPE, text=True) for t, x in (("head", ROOT), ("main", d))}
    for t, j in jobs.items():
        e = j.communicate()[1]; assert j.returncode == 0, e[-1200:]
    H, M = (json.load(open(tmp_path / f"{t}.json")) for t in ("head", "main"))
    L = []
    for y in H:
        for part in (0, 1):
            h, m, keys = H[y][part]["res"], M[y][part]["res"], H[y][part]["keys"]
            groups = {}
            for i, k in enumerate(keys): groups.setdefault((k[0], k[1], k[2], k[4]), []).append(i)
            for g, idx in groups.items():
                n = "household_net_income"
                worse = [i for i in idx if h[n][i] < m[n][i] - .01]; better = [i for i in idx if h[n][i] > m[n][i] + .01]
                if worse:
                    i = min(worse, key=lambda i: h[n][i] - m[n][i]); f = lambda v: f"{m[v][i]:.0f}->{h[v][i]:.0f}"
                    L.append(f"{y} {g}: worse {len(worse)} (pay {keys[worse[0]][3]}-{keys[worse[-1]][3]}) better {len(better)}; largest at {keys[i][3]}: net {f(n)} uc {f('universal_credit')} col {f('cost_of_living_support_payment')} tfc {f('tax_free_childcare')} grant {f('childcare_grant')}")
                elif better and g[1] == 10000: L.append(f"{y} {g}: worse 0 better {len(better)}")
        L.append(f"{y} entered as disabled, own choice worse than keeping UC: head {H[y][2]} main {M[y][2]}")
    pytest.fail("\n".join(x[:390] for x in L), pytrace=False)

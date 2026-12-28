import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

V = "f1a92af3a8bdc2016c501cc31312a98b7ca03898"
HERE = Path(__file__).parent


def test_homes(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_homes as z

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    script = tmp_path / "zz_homes.py"
    script.write_text((HERE / "zz_homes.py").read_text())
    R, L = {}, []
    for mode, tree in (("base", old), ("off", HERE.parents[1]), ("on", HERE.parents[1]), ("own", old), ("answered", HERE.parents[1])):
        t = time.time()
        out = tmp_path / f"{mode}.json"
        r = subprocess.run([sys.executable, str(script), mode, str(out)], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-1500:]
        R[mode] = json.load(open(out))
        L.append(f"{mode}: {R[mode].pop('_file')[-46:]} {time.time() - t:.0f} s, {len(R[mode])} homes")
    base, off, on, own, answered = (R[m] for m in ("base", "off", "on", "own", "answered"))
    hs = {str(h["n"]): h for h in z.homes()}
    L.append(f"without the new entries: {sum(off[n] != base[n] for n in base)} of {len(base)} homes differ from base (exact, {len(z.OUT)} results)")
    new = list(on)
    moved = [n for n in new if any(abs(on[n][v] - base[n][v]) > 0.01 for v in z.OUT)]
    L.append(f"with them: {len(moved)} of {len(new)} homes move")
    paid = lambda r, n: r[n]["pip"] + r[n]["adult_disability_payment"]
    hand = {n: z.by_hand(hs[n]) for n in new}
    L.append(f"PIP and ADP by hand: base equal {sum(abs(paid(base, n) - hand[n]) < 0.05 for n in new)}, on equal {sum(abs(paid(on, n) - hand[n]) < 0.05 for n in new)}, own equal {sum(abs(paid(own, n) - hand[n]) < 0.05 for n in new)} of {len(new)}")
    for r in R.values():
        for n in r:
            r[n]["PIP or ADP"] = paid(r, n)
    for name, new_run in (("on", on), ("answered", answered)):
        L.append(f"--- {name}")
        for v in ["PIP or ADP"] + z.OUT:
            d = {n: new_run[n][v] - base[n][v] for n in new}
            m = [n for n in new if abs(d[n]) > 0.01]
            e1 = {n: abs(base[n][v] - own[n][v]) for n in new}
            e2 = {n: abs(new_run[n][v] - own[n][v]) for n in new}
            far = [n for n in m if e2[n] > e1[n] + 0.01]
            L.append(f"{v}: {len(m)} move, {min([d[n] for n in m] + [0]):.2f} to {max([d[n] for n in m] + [0]):.2f}; {sum(e2[n] < e1[n] - 0.01 for n in m)} nearer, {len(far)} further; {sum(e2[n] <= 0.06 for n in new)} of {len(new)} equal")
            if v in ("PIP or ADP", "car_vehicle_excise_duty", "household_net_income", "universal_credit"):
                for n in sorted((n for n in new if e2[n] > 0.06), key=lambda n: (n not in far, -e2[n]))[:6]:
                    h = hs[n]
                    L.append(f"  {'FAR' if n in far else 'OFF'} {n} {h['year']} {h['region']} {h['car']} base {base[n][v]:.2f} on {new_run[n][v]:.2f} own {own[n][v]:.2f} " + str([{k: x for k, x in p.items() if 'pip' in k or 'adp' in k} for p in h["people"]])[:230])
    pytest.fail("\n".join(L), pytrace=False)

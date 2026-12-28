import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

V = "f1a92af3a8bdc2016c501cc31312a98b7ca03898"
HERE = Path(__file__).parent
PART = 1


def test_homes(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_own as z

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    script = tmp_path / "zz_own.py"
    script.write_text((HERE / "zz_own.py").read_text())
    R, L = {}, []
    for mode, tree in (("base", old), ("on", HERE.parents[1]), ("own", old), ("off", HERE.parents[1])):
        t = time.time()
        out = tmp_path / f"{mode}.json"
        r = subprocess.run([sys.executable, str(script), mode, str(PART), str(out)], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-1500:]
        R[mode] = json.load(open(out))
        L.append(f"{mode}: {R[mode].pop('_file')[-46:]} {time.time() - t:.0f} s, {len(R[mode])} homes")
    base, on, own, off = (R[m] for m in ("base", "on", "own", "off"))
    hs = {str(h["n"]): h for h in z.homes(PART)}
    L.append(f"without the new entries: {sum(off[n] != base[n] for n in base)} of {len(base)} differ (exact, {len(z.OUT)} results)")
    L.append("rates as published: " + str(all(max(abs(a - b) for a, b in zip(on[n]["_rates"], z.RATES[hs[n]["year"]])) < 1e-4 for n in on if hs[n]["year"] < 2027)) + "; later " + str({hs[n]["year"]: [round(x, 2) for x in on[n]["_rates"]] for n in on if hs[n]["year"] > 2026}))
    hand = {}
    for n, h in hs.items():
        rate = z.RATES.get(h["year"]) or base[n]["_rates"]
        hand[n] = 52 * sum({"NONE": 0, "STANDARD": rate[j], "ENHANCED": rate[j + 1]}[z.law(p, c, h["year"])] for _, p in h["people"] for c, j in (("dl", 0), ("m", 2)))
    for r in R.values():
        for n in r:
            r[n]["AWARD"] = r[n]["pip"] + r[n]["adult_disability_payment"]
    # duty by hand on the answered car of 1999 and of 1960
    bad = []
    k = 0
    for n, h in hs.items():
        if h["answered"] and h["car"] in ("old", "historic") and h["year"] < 2027:
            k += 1
            half = z.law(h["people"][0][1], "m", h["year"]) == "STANDARD"
            want = 0 if h["car"] == "historic" else z.DUTY[h["year"]] * (0.5 if half else 1)
            if abs(want - on[n]["car_vehicle_excise_duty"]) > 0.01:
                bad.append((n, want, on[n]["car_vehicle_excise_duty"], base[n]["car_vehicle_excise_duty"]))
    L.append(f"answered duty by hand: {k} cars, {len(bad)} wrong {bad[:5]}")
    L.append(f"award by hand: own (base with the bands) wrong {sum(abs(own[n]['AWARD'] - hand[n]) > 0.06 for n in hs)}")
    groups = {}
    for n, h in hs.items():
        groups.setdefault(h["g"], []).append(n)
    for v in ["AWARD"] + z.OUT:
        right = hand if v == "AWARD" else {n: own[n][v] for n in hs}
        for g, ns in ([*groups.items()] if v in ("AWARD", "car_vehicle_excise_duty", "household_net_income") else []) + [("all", list(hs))]:
            d = {n: on[n][v] - base[n][v] for n in ns}
            m = [n for n in ns if abs(d[n]) > 0.01]
            e1 = {n: abs(base[n][v] - right[n]) for n in ns}
            e2 = {n: abs(on[n][v] - right[n]) for n in ns}
            far = [n for n in m if e2[n] > e1[n] + 0.01]
            if g == "all" and not m and max(e2.values()) < 0.06:
                L.append(f"{v}: 0 move, all right")
                continue
            L.append(f"{v} [{g}]: {len(m)} of {len(ns)} move {min([d[n] for n in m] + [0]):.2f}..{max([d[n] for n in m] + [0]):.2f}; {sum(e2[n] < e1[n] - 0.01 for n in m)} nearer {len(far)} further; right now {sum(e2[n] <= 0.06 for n in ns)}, base {sum(e1[n] <= 0.06 for n in ns)}")
            if g == "all" and v in ("AWARD", "car_vehicle_excise_duty", "household_net_income"):
                off_ = sorted((n for n in ns if e2[n] > 0.06), key=lambda n: (n not in far, -e2[n]))
                for n in off_[:7]:
                    h = hs[n]
                    L.append(f"  {'FAR' if n in far else 'off'} {n} {h['g']} {h['year']} {h['region']} {h['car']}/{h['answered']} base {base[n][v]:.2f} on {on[n][v]:.2f} right {right[n]:.2f} " + str([[u[0], {k[4:]: x for k, x in p.items() if k[:4] == 'pip_'}] for u, p in h["people"]])[:270])
    pytest.fail("\n".join(L), pytrace=False)

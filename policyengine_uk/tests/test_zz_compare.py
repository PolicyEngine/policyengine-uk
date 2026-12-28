"""Main and the change against the law, on made-up homes. Fails on purpose."""
import collections, json, os, subprocess, sys
from pathlib import Path
import pytest
H = Path(__file__).parent; sys.path.insert(0, str(H))
import zz_homes as Z, zz_law as L
MAIN = "382c7826fe0f1920923489c96332cdee66cb1379"
SEED = 20261227
def test_compare(tmp_path):
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tmp_path / "main"), MAIN], check=True)
    ys = list(range(2016, 2027))
    sets = dict(ordinary=Z.homes(SEED, 3300, ys, False), rare=Z.homes(SEED + 1, 880, ys, True), repaired=Z.homes(SEED + 3, 990, ys, "repaired"), nations=Z.homes(SEED + 2, 1600, list(range(2015, 2031)), False, ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]))
    todo = [(k, i) for k in sets for i in range(len(sets[k]))]; todo.sort(key=lambda x: sets[x[0]][x[1]]["year"])
    half = len(todo) // 2; jobs = []
    for part, chunk in enumerate((todo[:half], todo[half:])):
        f = tmp_path / f"in{part}.json"; f.write_text(json.dumps([sets[k][i] for k, i in chunk]))
        for v, path in (("main", tmp_path / "main"), ("new", H.parents[1])):
            o = tmp_path / f"{v}{part}.json"
            jobs.append((v, chunk, o, subprocess.Popen([sys.executable, str(H / "zz_homes.py"), str(f), str(o)], env={**os.environ, "PYTHONPATH": str(path)}, cwd=tmp_path, stderr=subprocess.PIPE)))
    R = {"main": {}, "new": {}}; lines = []
    for v, chunk, o, p in jobs:
        e = p.communicate()[1]; assert p.returncode == 0, e.decode()[-1500:]
        d = json.loads(o.read_text()); assert ("/main/" in d["where"]) == (v == "main"), d["where"]
        R[v].update(zip(chunk, d["res"]))
    for name in ("ordinary", "rare", "repaired"):
        T = collections.OrderedDict(); worst = []; tr = collections.Counter(); ud = []; paid = collections.Counter()
        for i, h in enumerate(sets[name]):
            a, b = R["main"][name, i], R["new"][name, i]; s = h["s"]; inc, want = L.law(h)
            la, lb = a["maintenance_loan"][s], b["maintenance_loan"][s]; da, db = abs(la - want), abs(lb - want)
            t = T.setdefault(h["kind"], collections.Counter()); t["n"] += 1; t["main_ok"] += da < .5; t["new_ok"] += db < .5
            t["near"] += db < da - .5; t["far"] += db > da + .5; t["move"] += abs(la - lb) > .5
            t["big"] = max(t["big"], round(db - da))
            ud.append(lb - la); g = "pay" if h["people"][s].get("employment_income") else "no pay"; paid[g, "n"] += 1; paid[g, "main"] += da < .5; paid[g, "new"] += db < .5; paid[g, "far"] += db > da + .5; paid[g, "up"] += lb > la + .5; paid[g, "down"] += lb < la - .5
            if "travel_grant_clinical_placement" in h["people"][s] and sum(1 for p in h["people"] if p.get("in_HE")) == 1:
                w = L.travel(h); x, z = abs(a["travel_grant"][s] - w), abs(b["travel_grant"][s] - w); tr["n"] += 1; tr["main"] += x < 1; tr["new"] += z < 1; tr["near"] += z < x - 1; tr["far"] += z > x + 1
            if db > (.5 if name == "ordinary" else da + .5): worst.append((db > da + .5, h["kind"], h["year"], h["tenure"], h["entered"], [dict(p, f=f) for p, f in zip(h["people"], h["families"])], "main", la, a[Z.OUT[0]][s], "new", lb, b[Z.OUT[0]][s], "law", want, inc))
        tot = sum(T.values(), collections.Counter())
        lines.append(f"## {name} kind n main=law new=law move nearer further biggest")
        for k in sorted(T): c = T[k]; lines.append(f"{k} {c['n']} {c['main_ok']} {c['new_ok']} {c['move']} {c['near']} {c['far']} {c['big']}")
        lines.append(f"TOTAL {tot['n']} {tot['main_ok']} {tot['new_ok']} {tot['move']} {tot['near']} {tot['far']}")
        lines.append(f"loans up {sum(d > .5 for d in ud)} to {max(ud)}, down {sum(d < -.5 for d in ud)} to {min(ud)}; travel {dict(tr)}"); lines.append(" ".join(f"{k[0]}/{k[1]}={v}" for k, v in sorted(paid.items())))
        if name != "rare":
            worst.sort(key=lambda w: (not w[0], w[1])); seen = collections.Counter()
            for w in worst:
                seen[w[1], w[0]] += 1
                if seen[w[1], w[0]] <= 2: lines.append(json.dumps(w[1:])[:390].replace("employment_income", "pay").replace("maintenance_loan_living_arrangement", "arr").replace("personal_pension_contributions", "pen"))
    move = collections.defaultdict(list); other = 0; nonst = 0; netbad = 0
    for key in R["main"]:
        h = sets[key[0]][key[1]]; a, b = R["main"][key], R["new"][key]
        abroad = h["region"] in ("SCOTLAND", "WALES", "NORTHERN_IRELAND")
        for v in Z.OUT:
            for j, (x, y) in enumerate(zip(a[v], b[v])):
                if abs(x - y) > .005:
                    move[v].append(y - x); other += abroad; nonst += not h["people"][j].get("in_HE")
        d = sum(sum(b[v]) - sum(a[v]) for v in Z.OUT[2:]); netbad += abs(b["net"] - a["net"] - d) > .1
    lines.append("## moves, all people of all homes: up down largest-up largest-down")
    for v in Z.OUT: m = move[v] or [0]; lines.append(f"{v} {sum(x > 0 for x in m)} {sum(x < 0 for x in m)} {max(m):.2f} {min(m):.2f}")
    lines.append(f"other nations moved {other}; people who don't study moved {nonst}; net income moved otherwise than the grants {netbad}; homes {len(R['main'])}, homes outside England {sum(sets[k[0]][k[1]]['region'] in ('SCOTLAND','WALES','NORTHERN_IRELAND') for k in R['main'])}")
    for y in range(2015, 2031): lines.append(f"{y}: loans moved " + str(sum(abs(x - z) > .5 for k in R["main"] if sets[k[0]][k[1]]["year"] == y for x, z in zip(R["main"][k]["maintenance_loan"], R["new"][k]["maintenance_loan"])))) if y in (2015, 2027, 2028, 2029, 2030) else None
    pytest.fail("\n".join(lines), pytrace=False)

"""Throwaway comparison of three commits."""
import collections, json, os, subprocess, sys, tempfile
TREES = {"main": "3e1d734e204a40e327b9eda004c1a53c8058f0fa", "p3726": "bcf2c50b32a093bab5c70d3f32f3565c0d1f7422"}
NAT = ["NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
YEARS = [2016, 2022, 2023, 2024, 2025]
def sim(homes, year):
    from policyengine_uk import Simulation
    pe, bu, hh = {}, {}, {}
    for i, (fams, h) in enumerate(homes):
        names = []
        for j, (m, cap) in enumerate(fams):
            ns = [f"p{i}_{j}_{k}" for k in range(len(m))]; names += ns
            for n, p in zip(ns, m): pe[n] = {k: {year: v} for k, v in {**dict(age=40, state_pension=0, ni_class_3=0, housing_benefit_reported=0, is_household_head=(j == 0 and n == ns[0])), **p}.items()}
            bu[f"b{i}_{j}"] = {"members": ns, "benunit_reported_capital": {year: cap}, "would_claim_uc": {year: False}, "would_claim_pc": {year: True}}
        hh[f"h{i}"] = {"members": names, **{k: {year: v} for k, v in h.items()}}
    return Simulation(situation=dict(people=pe, benunits=bu, households=hh))
def pens(year, c3):
    out = []
    for reg in NAT:
        for age in (68, 82):
            for sp in range(7000, 15000, 500):
                out.append(([([dict(age=age, state_pension=sp, ni_class_3=c3, housing_benefit_reported=1)], -1)], dict(region=reg, rent=7800, council_tax=1800, savings=0, tenure_type="RENT_FROM_COUNCIL")))
    return out
VAR = {"alone, home savings": (-1, None), "adult child, no report": (-1, -1), "adult child reports 0": (-1, 0), "own report 20,000, child 0": (20000, 0)}
def shared(c3):
    out = []
    for v, (own, other) in VAR.items():
        for reg in NAT:
            for sp in range(7000, 16000, 250):
                f = [([dict(age=82, state_pension=sp, ni_class_3=c3, housing_benefit_reported=1)], own)]
                if other is not None: f.append(([dict(age=45)], other))
                out.append((f, dict(region=reg, rent=12000, council_tax=1800, savings=20000, tenure_type="RENT_FROM_COUNCIL")))
    return out
def worker(out, mode, c3):
    c3 = float(c3); res = {}
    if mode == "all":
        import numpy as np
        for y in YEARS:
            s = sim(pens(y, c3), y); d = {}
            for n, v in s.tax_benefit_system.variables.items():
                if v.definition_period != "year" or v.value_type not in (float, int, bool): continue
                try: a = np.asarray(s.calculate(n, y), dtype=float)
                except Exception: continue
                if len(a) == len(pens(y, c3)): d[n] = [round(float(x), 2) for x in a]
            res[str(y)] = d
    else:
        for y in (2016, 2023, 2025):
            s = sim(shared(c3), y)
            first = lambda n: [round(float(x), 2) for x in s.calculate(n, y, map_to="household")]
            res[str(y)] = {n: first(n) for n in ("savings_credit", "guarantee_credit", "housing_benefit", "housing_benefit_assessable_capital")}
    json.dump(res, open(out, "w"))
if __name__ == "__main__" and len(sys.argv) == 4:
    worker(*sys.argv[1:]); sys.exit()
def test_all():
    import pytest
    t = tempfile.mkdtemp(); root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); roots = {"branch": root}
    for n, c in TREES.items():
        subprocess.run(["git", "-C", root, "fetch", "--quiet", "--depth", "1", "origin", c], check=True)
        subprocess.run(["git", "-C", root, "worktree", "add", "--quiet", "--detach", f"{t}/{n}", c], check=True); roots[n] = f"{t}/{n}"
    src = open(os.path.abspath(__file__)).read(); R = {}; L = []
    jobs = [("main", "all", 907.4), ("branch", "all", 907.4), ("branch", "all", 0), ("main", "all", 0)], [("main", "sh", 907.4), ("branch", "sh", 907.4), ("p3726", "sh", 907.4), ("p3726", "sh", 0), ("main", "sh", 0), ("branch", "sh", 0)]
    for group in jobs[1:]:
        ps = []
        for n, m, c in group:
            o = f"{t}/{n}{m}{c}.json"; w = o + ".py"; open(w, "w").write(src)
            ps.append(((n, m, c), o, subprocess.Popen([sys.executable, w, o, m, str(c)], cwd=roots[n], env=dict(os.environ, PYTHONPATH=roots[n]), stdout=open(o + ".log", "w"), stderr=subprocess.STDOUT)))
        for k, o, p in ps:
            p.wait(); R[k] = json.load(open(o)) if p.returncode == 0 else None
            if p.returncode: L.append(f"ERR {k} " + open(o + ".log").read()[-600:])
    def cmp(a, b, label):
        L.append("== " + label)
        if not R[a] or not R[b]: return
        e = collections.OrderedDict()
        for y in R[a]:
            for v, xs in R[a][y].items():
                for i, (x, z) in enumerate(zip(xs, R[b][y].get(v, xs))):
                    if abs(z - x) > .011:
                        q = e.setdefault(v, [0, 0, 0, 0, set(), None]); q[0 if z > x else 1] += 1; q[2] = min(q[2], z - x); q[3] = max(q[3], z - x); q[4].add(y)
                        if q[5] is None or abs(z - x) > abs(q[5][1] - q[5][0]): q[5] = (x, z, y, NAT[i // 32][:8], (68, 82)[i // 16 % 2], 7000 + 500 * (i % 16))
        for v, q in e.items(): L.append(f"{v}: up {q[0]} down {q[1]} [{q[2]:.2f},{q[3]:.2f}] {','.join(sorted(q[4]))} eg {q[5]}")
    L.append("== shared homes")
    names = list(VAR)
    keys = jobs[1]
    if all(R[k] for k in keys):
        for y in ("2016", "2023", "2025"):
            for vi, v in enumerate(names):
                hb = {k: R[k][y]["housing_benefit"][vi * 144:(vi + 1) * 144] for k in keys}; cp = {k: R[k][y]["housing_benefit_assessable_capital"][vi * 144:(vi + 1) * 144] for k in keys}
                m, b, q, q0, m0, b0 = keys
                up = [i for i in range(144) if hb[b][i] > hb[m][i] + .01]; dn = [i for i in range(144) if hb[b][i] < hb[m][i] - .01]
                L.append(f"{y} {v}: HB up {len(up)} down {len(dn)}; branch with C3 != main without {sum(abs(hb[b][i] - hb[m0][i]) > .01 for i in range(144))}")
                for grp in (up, dn):
                    if grp:
                        i = max(grp, key=lambda i: abs(hb[b][i] - hb[m][i]))
                        L.append(f"   {NAT[i // 36][:8]} SP {7000 + 250 * (i % 36)} HB/cap main {hb[m][i]}/{cp[m][i]} branch {hb[b][i]}/{cp[b][i]} main none {hb[m0][i]}/{cp[m0][i]} 3726 C3 {hb[q][i]}/{cp[q][i]} 3726 none {hb[q0][i]}/{cp[q0][i]} SC {R[m][y]['savings_credit'][vi*144+i]}>{R[b][y]['savings_credit'][vi*144+i]} GC {R[m][y]['guarantee_credit'][vi*144+i]}>{R[b][y]['guarantee_credit'][vi*144+i]}")
    lines = []
    for l in L:
        while l: lines.append(l[:380]); l = l[380:] and "   .." + l[380:]
    pytest.fail("TABLE\n" + "\n".join(lines[-85:]) if len(lines) > 85 else "TABLE\n" + "\n".join(lines), pytrace=False)

import json, lzma, pickle, sys, threading, warnings
warnings.filterwarnings("ignore")
import numpy as np
import policyengine_uk
from policyengine_uk import Simulation
def situation(sim):
    y = sim["y"]; P, B, H = {}, {}, {}
    for i, (reg, hh, fams) in enumerate(sim["homes"]):
        hm = []
        for j, (fi, people) in enumerate(fams):
            m = []
            for k, a in enumerate(people):
                n = f"h{i}f{j}p{k}"; m.append(n)
                P[n] = {v: {y: x} for v, x in a.items()}
            B[f"b{i}_{j}"] = dict(members=m, **{v: {y: x} for v, x in fi.items()}); hm += m
        H[f"h{i}"] = dict(members=hm, region={y: reg}, **{v: {y: x} for v, x in hh.items()})
    return dict(people=P, benunits=B, households=H)
def go():
    v, chunk, n, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    from pathlib import Path
    spec = json.loads(lzma.decompress((Path(sys.argv[5]) / "spec.xz").read_bytes()))
    print(policyengine_uk.__file__); res = {}
    for q in range(chunk, len(spec), n):
        s = spec[q]
        if v not in s.get("v", ["main", "branch"]): continue
        try:
            kw = {"reform": s["reform"]} if s.get("reform") else {}
            sim = Simulation(situation=situation(s), **kw)
            names = s["names"]
            if names == "ALL": names = [x for x in sim.tax_benefit_system.variables]
            r = {}
            for x in names:
                try:
                    a = sim.calculate(x, s["y"])
                    if s["names"] == "ALL" and np.asarray(a).dtype.kind not in "fib": continue
                    r[x] = np.asarray(a).astype(np.float32) if np.asarray(a).dtype.kind in "fib" else np.asarray([str(z) for z in a])
                except Exception as e:
                    if s["names"] != "ALL": r[x] = repr(e)[:200]
            res[q] = r
        except Exception as e:
            res[q] = repr(e)[:400]
    pickle.dump(res, open(out, "wb"))
sys.setrecursionlimit(60000); threading.stack_size(512 * 1024 * 1024)
t = threading.Thread(target=go); t.start(); t.join()

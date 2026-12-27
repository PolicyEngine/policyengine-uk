"""Throwaway: which yearly variables reach gift_aid_charge."""
import sys, time, zlib, base64
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_deep_q3 import CUT, RATE, Y, build


@pytest.mark.parametrize("reform", ["cut", "rate"])
def test_graph(reform, monkeypatch):
    sys.setrecursionlimit(4000)
    edges, stack = {}, []
    original = Simulation.calculate

    def spy(self, name, *a, **k):
        if stack:
            edges.setdefault(stack[-1], set()).add(name)
        stack.append(name)
        try:
            return original(self, name, *a, **k)
        finally:
            stack.pop()

    monkeypatch.setattr(Simulation, "calculate", spy)
    t0 = time.time()
    sim = build(dict(cut=CUT, rate=RATE)[reform])
    names = sorted(n for n, v in sim.tax_benefit_system.variables.items() if str(v.definition_period) == "year" and not v.is_input_variable())
    bad, slow = [], []
    for i, n in enumerate(names):
        t = time.time()
        if t - t0 > 1000: bad.append(f"STOPPED at {i} {n}"); break
        del stack[:]
        try: sim.calculate(n, Y)
        except Exception as e: bad.append(f"{n}:{type(e).__name__}:{str(e)[:40]!r}")
        if time.time() - t > 5: slow.append(f"{n} {time.time()-t:.0f}s")
    reach, new = {"gift_aid_charge"}, True
    while new:
        new = [n for n, c in edges.items() if n not in reach and c & reach]
        reach |= set(new)
    out = [n for n in names if n in reach]
    z = base64.b85encode(zlib.compress(" ".join(out).encode(), 9)).decode()
    lines = [f"GRAPH|{reform}|yearly {len(names)}|reach {len(out)}|{time.time()-t0:.0f}s|z {len(z)}", "BAD|" + " ; ".join(bad)[:350], "SLOW|" + " ; ".join(slow)[:350]]
    lines += [f"Z{i:02d}|{z[k:k+370]}" for i, k in enumerate(range(0, len(z), 370))]
    pytest.fail("\n".join(lines), pytrace=False)

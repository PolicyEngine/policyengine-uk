"""Throwaway: the deepest chain with the frames at each value."""
import sys
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_deep_q3 import CUT, RATE, Y, build


@pytest.mark.parametrize("variable", ["gov_balance", "universal_credit", "tv_licence", "income_tax"])
def test_chain(variable, monkeypatch):
    here, f = 0, sys._getframe()
    while f: here += 1; f = f.f_back
    peak, chain, stack = [0], [], []
    original = Simulation.calculate

    def spy(self, name, *a, **k):
        n, f = 0, sys._getframe()
        while f: n += 1; f = f.f_back
        stack.append(f"{name}{'' if self.branch_name == 'default' else '@' + self.branch_name[:12]}:{n - here}")
        try:
            if n > peak[0]:
                peak[0] = n; chain[:] = stack
            return original(self, name, *a, **k)
        finally:
            stack.pop()

    monkeypatch.setattr(Simulation, "calculate", spy)
    sys.setrecursionlimit(4000)
    out = [round(float(x), 2) for x in build(CUT).calculate(variable, Y)]
    text = " > ".join(chain)
    pytest.fail("\n".join([f"CHAIN|{variable}|{peak[0] - here}|{out}"] + [text[i:i + 380] for i in range(0, len(text), 380)]), pytrace=False)

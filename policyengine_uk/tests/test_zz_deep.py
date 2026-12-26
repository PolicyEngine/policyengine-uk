"""Throwaway: what the deepest call chain is made of."""
import sys
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_homes import situation


def chain(error):
    tb, out, n = error.__traceback__, [], 0
    while tb is not None:
        f = tb.tb_frame
        n += 1
        name = f.f_code.co_name
        file = f.f_code.co_filename.split("/")[-1][:-3]
        if "policyengine_uk" in f.f_code.co_filename and name not in ("<lambda>",):
            pop = f.f_locals.get("benunit", f.f_locals.get("person", f.f_locals.get("household", f.f_locals.get("population"))))
            br = getattr(getattr(pop, "simulation", None), "branch_name", "?")
            out.append(f"{n}:{file}{'' if name.startswith('formula') else '.' + name}[{br}]")
        tb = tb.tb_next
    return n, out


@pytest.mark.parametrize("what", ["whole", "peak"])
def test_deep(what):
    sim = Simulation(situation=situation(carer_homes(500, 1)))
    peak = [0, ""]
    if what == "peak":
        sys.setrecursionlimit(6000)
        old = Simulation.calculate
        def depth():
            f, n = sys._getframe(), 0
            while f: n += 1; f = f.f_back
            return n
        import policyengine_core.simulations.simulation as core
        real = core.Simulation.calculate
        def spy(self, variable, *a, **k):
            d = depth()
            if d > peak[0]:
                peak[:] = [d, f"{variable}[{self.branch_name}]"]
                f, seq = sys._getframe(), []
                while f:
                    if f.f_code.co_name.startswith("formula") or "uc_award" in f.f_code.co_filename or f.f_code.co_name.startswith("without_"):
                        seq.append(f.f_code.co_filename.split("/")[-1][:-3])
                    f = f.f_back
                peak.append(seq[::-1]) if len(peak) < 3 else peak.__setitem__(2, seq[::-1])
            return real(self, variable, *a, **k)
        core.Simulation.calculate = spy
        try:
            for v in ("esa_income", "household_net_income"):
                sim.calculate(v, 2021)
        finally:
            core.Simulation.calculate = real
        seq = peak[2] if len(peak) > 2 else []
        raise AssertionError(f"PEAK {peak[0]} {peak[1]}\n" + "\n".join(" > ".join(seq[i:i + 8]) for i in range(0, len(seq), 8)))
    try:
        sim.calculate("household_net_income", 2021)
    except RecursionError as error:
        n, out = chain(error)
        raise AssertionError(f"DEEP {n}\n" + "\n".join(" > ".join(out[i:i + 5]) for i in range(0, len(out), 5))) from None
    except Exception as error:
        e = error.__cause__ or error.__context__ or error
        n, out = chain(e if len(chain(e)[1]) > len(chain(error)[1]) else error)
        raise AssertionError(f"DEEP other {type(error).__name__} {n}\n" + "\n".join(" > ".join(out[i:i + 5]) for i in range(0, len(out), 5))) from None

"""Throwaway: what the deepest call chain is made of."""
import sys
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_homes import situation

SHORT = {"default": "", "tax_credits_pension_credit_passport": "P", "uc_non_dep_pension_credit": "N", "esa_income_limit": "L"}


@pytest.mark.parametrize("limit", [850, 900, 950, 1000])
def test_deep(limit):
    sim = Simulation(situation=situation(carer_homes(500, 1)))
    f, n = sys._getframe(), 0
    while f: n += 1; f = f.f_back
    sys.setrecursionlimit(limit + n)
    best = (0, [])
    try:
        sim.calculate("household_net_income", 2021)
    except Exception as error:
        e, seen = error, set()
        while e is not None and id(e) not in seen:
            seen.add(id(e))
            tb, out, k = e.__traceback__, [], 0
            while tb is not None:
                f = tb.tb_frame; k += 1
                name, file = f.f_code.co_name, f.f_code.co_filename
                if "/variables/" in file or "/utils/" in file:
                    pop = next((f.f_locals[x] for x in ("benunit", "person", "household", "population", "family") if x in f.f_locals), None)
                    br = getattr(getattr(pop, "simulation", None), "branch_name", "?")
                    out.append(f"{k}:{file.split('/')[-1][:-3]}{'' if name.startswith('formula') else '.' + name}[{SHORT.get(br, br)}]")
                tb = tb.tb_next
            if k > best[0]: best = (k, out)
            e = e.__cause__ or e.__context__
        out = best[1]
        raise AssertionError(f"DEEP {limit} {best[0]} {type(error).__name__}\n" + "\n".join(" ".join(out[i:i + 5]) for i in range(0, len(out), 5))) from None
    raise AssertionError(f"FITS {limit}")

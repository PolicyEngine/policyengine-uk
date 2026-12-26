"""Throwaway: the results of the made-up homes, to compare main itself with the main rule."""
import hashlib, importlib.util, pathlib
import numpy as np, pytest
from policyengine_uk import Simulation
spec = importlib.util.spec_from_file_location("own_pay_compare", pathlib.Path(__file__).parent / "test_own_pay_compare.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)

@pytest.mark.parametrize("start", range(4))
def test_every_year_digest(start):
    lines = []
    for year in range(2015 + start, 2031, 4):
        s = [C.build(k, year)[0] for k in (C.KINDS, C.ENTERED)]
        def digest(names, **how):
            h = hashlib.sha256()
            for x in s:
                sim = Simulation(situation=x, **how)
                for n in names: h.update(np.asarray(sim.calculate(n, year)).tobytes())
            return h.hexdigest()[:10]
        loans = ["maintenance_loan", "travel_grant", "household_net_income"] + C.LOAN
        lines.append(f"@d{year} plain grants {digest(C.SAME)} loans {digest(loans)} | main rule grants {digest(C.SAME, reform=C.MainRule)} loans {digest(loans, reform=C.MainRule)}")
    pytest.fail("\n".join(lines), pytrace=False)

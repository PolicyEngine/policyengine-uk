"""Throwaway: where the time goes."""
import cProfile, io, pstats
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation


def test_profile():
    many = [h for h in homes(3000, 42) if not any("universal_credit" in u for u in h[1].values())]
    warm = Simulation(situation=situation(many[:20], 2021))
    warm.calculate("household_net_income", 2021)
    s = Simulation(situation=situation(many, 2021))
    p = cProfile.Profile()
    p.enable()
    s.calculate("household_net_income", 2021)
    p.disable()
    f = io.StringIO()
    pstats.Stats(p, stream=f).sort_stats("cumulative").print_stats("uc_|household_subset|council_tax_benefit|housing_benefit.py|best_start|childcare|pension_credit.py|income_support.py|scottish_child|get_branch|set_input|calculate_tax", 60)
    f2 = io.StringIO()
    pstats.Stats(p, stream=f2).sort_stats("tottime").print_stats(18)
    raise AssertionError("\n".join(l[:150] for l in (f.getvalue() + f2.getvalue()).splitlines()))

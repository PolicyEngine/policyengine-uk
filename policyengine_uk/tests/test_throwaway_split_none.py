"""Throwaway: no hospital input set. Prints a digest to compare with main's."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk.tests.throwaway_split_tool import draw_home, simulate, CASES, PREMIUM, OLD


@pytest.mark.parametrize("nation, year", CASES)
def test_none(nation, year):
    d = hashlib.sha256()
    n = 0
    for named in (False, True):
        homes = [draw_home(random.Random(f"none{nation}{year}{named}{i}"), named, False) for i in range(1500)]
        sim, _ = simulate(nation, year, homes)
        for k in ("council_tax_reduction_premiums", "council_tax_reduction_applicable_amount", "council_tax_reduction", "housing_benefit_severe_disability_premium", "pension_credit", "household_net_income"):
            d.update(np.asarray(sim.calculate(k, year)).tobytes())
        if PREMIUM in sim.tax_benefit_system.variables:
            assert (sim.calculate(PREMIUM, year) == sim.calculate(OLD, year)).all()
        n += len(homes)
    raise AssertionError(f"@@ {nation} {year} homes {n} digest {d.hexdigest()[:20]}")

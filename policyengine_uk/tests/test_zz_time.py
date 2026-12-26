"""Throwaway: the same homes on two commits."""
import hashlib
import time
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation

PAY = ["universal_credit", "tax_free_childcare", "scottish_child_payment", "best_start_foods", "best_start_grant", "council_tax_benefit", "housing_benefit", "pension_credit", "esa_income", "income_support", "northern_ireland_energy_payment", "targeted_childcare_entitlement", "extended_childcare_entitlement", "wales_childcare_offer", "household_net_income"]


def table(drawn, year):
    sim = Simulation(situation=situation(drawn, year))
    return {v: np.asarray(sim.calculate(v, year, map_to="household")) for v in PAY}


@pytest.mark.parametrize("year", [2015, 2016, 2018, 2019, 2020, 2022, 2023, 2024, 2025, 2026, 2028, 2030])
def test_other_years(year):
    drawn = homes(150, 100 + year, year)
    drawn = [h for h in drawn if not any("universal_credit" in u for u in h[1].values())]
    t = table(drawn, year)
    raise AssertionError(f"DIGEST {year} {len(drawn)} " + hashlib.md5(b"".join(t[v].tobytes() for v in PAY)).hexdigest()[:12] + f" {t['household_net_income'].sum():.2f} {t['universal_credit'].sum():.2f}")


@pytest.mark.parametrize("seed", [21, 22])
def test_entered_awards_2021(seed):
    drawn = homes(600, seed)
    for _, units, _ in drawn:
        units[next(iter(units))].setdefault("universal_credit", 1_200)
    t = table(drawn, 2021)
    raise AssertionError(f"DIGEST entered {seed} {len(drawn)} " + hashlib.md5(b"".join(t[v].tobytes() for v in PAY)).hexdigest()[:12] + f" {t['household_net_income'].sum():.2f}")


@pytest.mark.parametrize("seed", [31, 32, 33, 34, 35, 36])
def test_2021(seed):
    drawn = [h for h in homes(700, seed) if not any("universal_credit" in u for u in h[1].values())]
    t = table(drawn, 2021)
    raise AssertionError(f"DIGEST main {seed} " + " ".join(f"{t[v].sum():.1f}" for v in PAY) + " net " + hashlib.md5(np.rint(t["household_net_income"].astype(float)).astype(int).tobytes()).hexdigest()[:10])


def test_time():
    many = [h for h in homes(3000, 42) if not any("universal_credit" in u for u in h[1].values())]
    out = []
    for year in (2021, 2020, 2021):
        s = Simulation(situation=situation(many, year))
        t = time.time()
        s.calculate("household_net_income", year)
        out.append(f"{year} {time.time() - t:.1f}s")
    raise AssertionError(f"TIME {len(many)} homes " + " ".join(out))

"""Throwaway: years before 2015, on two commits: each result or its error."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation

PAY = ["universal_credit", "uc_maximum_amount", "uc_income_reduction", "uc_work_allowance", "tax_free_childcare", "scottish_child_payment", "best_start_foods",
       "best_start_grant", "council_tax_benefit", "housing_benefit", "pension_credit", "esa_income", "income_support", "northern_ireland_energy_payment",
       "targeted_childcare_entitlement", "extended_childcare_entitlement", "wales_childcare_offer", "working_tax_credit", "child_tax_credit",
       "winter_fuel_allowance", "tv_licence", "uc_benefit_cap_reduction", "tax_credits", "household_net_income", "ctc_entitlement", "is_scp_eligible"]


@pytest.mark.parametrize("year", [2005, 2010, 2011, 2012, 2013, 2014])
def test_early(year):
    drawn = homes(60, 5, year)
    out = []
    for name in PAY:
        s = Simulation(situation=situation(drawn, year))
        try:
            v = np.asarray(s.calculate(name, year))
            out.append(f"{name}={hashlib.md5(v.tobytes()).hexdigest()[:6]}")
        except Exception as e:
            out.append(f"{name}!{type(e).__name__[:9]}")
    zero = {"tax_credits_reduction": 0, "CTC_child_element": 1000, "CTC_disabled_child_element": 0, "CTC_severely_disabled_child_element": 0, "WTC_maximum_rate": 500, "would_claim_CTC": True, "would_claim_WTC": True}
    for name in ("child_tax_credit", "working_tax_credit", "housing_benefit", "income_support"):
        own = {"housing_benefit": {"housing_benefit_pre_benefit_cap": 900, "housing_benefit_benefit_cap_reduction": 0}, "income_support": {"income_support_entitlement": 700, "legacy_benefits_closed": False}}.get(name, zero)
        extra = {n: own for _, units, _ in drawn for n in units}
        try:
            v = np.asarray(Simulation(situation=situation(drawn, year, extra=extra)).calculate(name, year))
            out.append(f"in:{name}={hashlib.md5(v.tobytes()).hexdigest()[:6]}/{v.sum():.0f}")
        except Exception as e:
            out.append(f"in:{name}!{type(e).__name__[:9]}")
    raise AssertionError("\n".join(f"EARLY {year} " + " ".join(out[i:i + 6]) for i in range(0, len(out), 6)))

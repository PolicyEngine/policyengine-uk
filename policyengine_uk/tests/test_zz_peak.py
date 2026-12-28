"""Throwaway: the deepest nesting of each yearly value, asked for first in a fresh simulation."""
import sys, time, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_deep_q3 import CUT, RATE, Y, build

REFORM = 'rate'
NAMES = """uc_award_carries_deductions
uc_benefit_cap_welfare_benefits
uc_child_index
uc_childcare_element_claimed
uc_deduction_rate
uc_deductions
uc_earned_income_before_work_allowance
uc_eligible_rent
uc_expected_hours
uc_has_deduction
uc_householder_rent_is_allowed
uc_housing_costs_element
uc_income_reduction
uc_income_tax_on_earnings
uc_income_tax_on_trade
uc_individual_child_element
uc_individual_disabled_child_element
uc_individual_earned_income
uc_individual_earned_income_before_mif
uc_individual_non_dep_deduction
uc_individual_non_dep_deduction_eligible
uc_individual_severely_disabled_child_element
uc_is_child_born_before_child_limit
uc_is_child_limit_affected
uc_is_excepted_from_education_condition
uc_is_ineligible_partner
uc_is_responsible_carer
uc_latent_deduction_rate
uc_limited_capability_for_WRA
uc_limited_capability_for_work
uc_maximum_amount
uc_maximum_childcare_element_amount
uc_maximum_reduction
uc_meets_administrative_earnings_threshold
uc_meets_earnings_threshold
uc_member_of_couple_claims_as_single_person
uc_mif_applies
uc_minimum_income_floor
uc_minimum_income_floor_gross
uc_minimum_income_floor_income_tax
uc_minimum_income_floor_national_insurance
uc_non_dep_deduction_exempt
uc_non_dep_deductions
uc_non_dep_deductions_renter_exempt
uc_non_dep_receives_pension_credit
uc_non_dependants_counted
uc_receiving_education
uc_standard_allowance
uc_standard_allowance_claimant_type
uc_tariff_income
uc_unable_to_provide_childcare
uc_unearned_income
uc_work_allowance
uc_work_related_group
uc_work_related_group_apart_from_earnings
uncapped_BRMA_LHA_rate
universal_credit
universal_credit_pre_benefit_cap
unused_pension_annual_allowance
unused_personal_allowance
uses_property_allowance
wales_childcare_offer
wales_childcare_offer_eligible
wales_childcare_offer_parent_condition
wales_childcare_offer_per_child
warm_home_discount
westminster_council_tax_reduction
westminster_council_tax_reduction_individual_non_dep_deduction
westminster_council_tax_reduction_non_dep_deductions
winter_fuel_allowance
winter_fuel_payment
winter_fuel_payment_charge
winter_fuel_payment_charge_ceiling
winter_fuel_payment_eligible
winter_heating_payment
working_age_benefits_premiums
working_tax_credit
working_tax_credit_pre_minimum
would_receive_warm_home_discount
wtc_entitlement
wtc_terminated_by_universal_credit_claim""".split()


@pytest.mark.parametrize("shard", range(4))
def test_peak(shard, monkeypatch):
    here, f = 0, sys._getframe()
    while f: here += 1; f = f.f_back
    peak = [0]
    original = Simulation.calculate
    frame = sys._getframe

    def spy(self, name, *a, **k):
        # frame(n) fails unless more than n calls are nested.
        try:
            while True:
                frame(peak[0])
                peak[0] += 1
        except ValueError:
            pass
        return original(self, name, *a, **k)

    sys.setrecursionlimit(4000)
    t0 = time.time()
    fresh = build(dict(cut=CUT, rate=RATE)[REFORM])
    made = time.time() - t0
    monkeypatch.setattr(Simulation, "calculate", spy)
    out, copies = [], 0.0
    for name in NAMES[shard::4]:
        if time.time() - t0 > 1040: break
        t = time.time(); sim = fresh.clone(); copies += time.time() - t
        peak[0] = 0
        try:
            v = np.asarray(sim.calculate(name, Y))
            v = np.round(v.astype(float), 2) + 0.0 if v.dtype.kind in "fiub" else v
            code = f"{zlib.crc32(' '.join(map(str, v.tolist())).encode()) & 0xffff:04x}"
        except Exception as e:
            code = type(e).__name__
        out.append(f"{peak[0] - here}:{code}")
        del sim
    n = len(NAMES[shard::4])
    text = " ".join(out)
    pytest.fail("\n".join([f"PEAK|{shard}|{len(out)}/{n}|build {made:.0f}s|copies {copies:.0f}s|{time.time() - t0:.0f}s"] + [f"Q|{shard}|{text[i:i + 370]}" for i in range(0, len(text), 370)]), pytrace=False)

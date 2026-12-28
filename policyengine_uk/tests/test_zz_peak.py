"""Throwaway: the deepest nesting of each yearly value, asked for first in a fresh simulation."""
import sys, time, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_deep_q3 import CUT, RATE, Y, build

REFORM = 'rate'
NAMES = """marriage_allowance_if_income_conditions_met
marriage_allowance_relinquished
marriage_allowance_tax_reduction_limit
meets_marriage_allowance_income_conditions
meets_tax_credit_criteria_for_targeted_childcare_entitlement
meets_uc_minimum_age_condition
merton_council_tax_reduction
merton_council_tax_reduction_individual_non_dep_deduction
merton_council_tax_reduction_non_dep_deductions
net_income
net_income_before_trade_loss_relief
newham_council_tax_reduction
newham_council_tax_reduction_non_dep_deductions
non_savings_income_after_allowances
non_savings_taxable_income
oxford_council_tax_reduction
oxford_council_tax_reduction_individual_non_dep_deduction
oxford_council_tax_reduction_non_dep_deductions
oxford_council_tax_reduction_universal_credit_other_income
parents_learning_allowance
parents_learning_allowance_eligible
pawhp
pawhp_eligible
pension_age_benefits_premiums
pension_age_winter_heating_payment
pension_annual_allowance
pension_annual_allowance_adjusted_income
pension_annual_allowance_chargeable_amount
pension_annual_allowance_threshold_income
pension_credit
pension_credit_earnings_disregard
pension_credit_employment_income_tax
pension_credit_entitlement
pension_credit_income
pension_credit_income_tax_without_earnings
pension_credit_income_tax_without_employment_income
pension_credit_self_employment_deductions
pension_credit_self_employment_income_tax
pension_tax_allowance
personal_allowance
personal_pension_contributions_tax
plan_2_interest_rate
post_tax_income
poverty_gap
poverty_gap_ahc
poverty_gap_bhc
pre_budget_change_household_benefits
pre_budget_change_household_net_income
pre_budget_change_household_tax
pre_budget_change_ons_household_income_decile
property_allowance_deduction
property_finance_cost_relief
property_finance_costs_carried_forward
property_finance_costs_relieved
property_income_tax
real_hbai_household_net_income
real_hbai_household_net_income_ahc
real_household_net_income
real_household_net_income_ahc
received_allowances
received_allowances_dividend_income
received_allowances_earned_income
received_allowances_savings_income
receives_uc_carer_element
receives_uc_with_limited_capability_for_work
relative_capital_gains_mtr_change
relative_capital_gains_retention_rate_change
relative_income_change
relative_wage_change
rent_a_room_income_tax
rent_a_room_income_tax_after_reductions
savings_allowance
savings_credit
savings_credit_income
savings_income_tax
savings_starter_rate_income
scottish_child_payment
severe_disability_minimum_guarantee_addition
severe_disability_premium
severe_disability_premium_before_non_dependant_test
simulated_council_tax_reduction_benunit
squared_poverty_gap_ahc
squared_poverty_gap_bhc
student_loan_interest_rate
student_loan_repaid_through_tax_return
student_loan_repayment
student_loan_repayments
support_for_mortgage_interest_higher_limit_applies
targeted_childcare_eligible_child
targeted_childcare_entitlement
targeted_childcare_entitlement_eligible
tax
tax_band
tax_credits_applicable_income
tax_credits_reduction
tax_free_childcare
tax_free_childcare_eligible
tax_free_childcare_eligible_declaration_periods
tax_free_childcare_eligible_without_universal_credit
tax_free_childcare_meets_income_requirements
tax_free_childcare_program_eligible
tax_free_childcare_without_universal_credit
tax_modelling
taxable_property_income
taxable_property_income_after_allowances
taxed_dividend_income
taxed_income
taxed_savings_income
total_income
total_income_charged_to_tax
trade_loss_relief_against_general_income
trade_loss_relief_against_savings_and_dividends
travel_grant_household_income
tv_licence
tv_licence_discount
tv_licence_free_licence_share
two_child_limit_payment
uc_LCWRA_element
uc_LHA_cap
uc_advance_repayment_amount
uc_award_carries_deductions
uc_benefit_cap
uc_benefit_cap_reduction
uc_benefit_cap_reduction_after_floor
uc_benefit_cap_welfare_benefits
uc_carer_element
uc_carer_element_included_for_claimant
uc_child_element
uc_child_index
uc_child_limit_disregarded
uc_child_limit_position
uc_childcare_element
uc_childcare_element_claimed
uc_childcare_element_eligible_children
uc_childcare_work_condition
uc_deduction_combination
uc_deduction_rate
uc_deductions
uc_disability_elements
uc_earned_income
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

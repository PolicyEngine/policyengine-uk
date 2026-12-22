"""Gate for the round 4 firm taxes (small levies) in the firm totals.

Ten new taxes are terms of ``firm_tax`` and ``firm_only_tax``: the annual tax
on enveloped dwellings, stamp taxes on shares at 1.5%, vaping products duty,
the economic crime levy, the statutory gambling levy, the horserace betting
levy, the immigration skills charge, the HGV road user levy, the carbon border
adjustment mechanism and Scottish air departure tax. Customs duty, added
after them, is a term of both too and is checked here the same way. Bingo
duty reaches
``firm_tax`` only, through ``firm_gambling_duty``, since household
``bingo_duty`` reads the same rate.

A firm that supplies every firm input that existed at a3563d353 (the base of
this change) and none of the new ones pays none of the new taxes from 2016 to
2028, and its totals equal those pinned from a3563d353. A firm that supplies
every new input raises each total by exactly the new taxes that belong in it.
A reform to each new ``firm_only_tax`` member moves ``firm_tax_change_total``;
a bingo rate reform does not. Vaping products duty and Scottish air departure
tax are consumer terms of the ``firm_tax_incidence`` lump-sum guard; the other
new taxes are not.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_incidence import (
    _consumer_terms_changed,
)

YEARS = tuple(range(2016, 2029))
ALWAYS = "2015-01-01.2035-12-31"
NEW_TAXES = (
    "firm_annual_tax_on_enveloped_dwellings",
    "firm_stamp_tax_on_shares_higher_rate",
    "firm_vaping_products_duty",
    "firm_economic_crime_levy",
    "firm_gambling_levy",
    "firm_horserace_betting_levy",
    "firm_immigration_skills_charge",
    "firm_hgv_road_user_levy",
    "firm_carbon_border_adjustment_mechanism",
    "scottish_air_departure_tax",
    "firm_customs_duty",
)
CONSUMER_TAXES = ("firm_vaping_products_duty", "scottish_air_departure_tax")
BINGO = "firm_bingo_duty"

# Every firm input at a3563d353 except firm_id and firm_weight, frozen here.
# Money and quantities are positive, shares 0.5, counts 3, most booleans the
# opposite of their default; the overrides make most firm_tax terms positive.
OLD_INPUTS = {
    "firm_aggregates_levy_tonnes": 10_000.0,
    "firm_aia_share": 0.5,
    "firm_aia_transition_restricted_share": 0.5,
    "firm_alcohol_lpa_8_5_to_22": 10_000.0,
    "firm_alcohol_lpa_above_22": 10_000.0,
    "firm_alcohol_lpa_beer_3_5_to_8_5": 10_000.0,
    "firm_alcohol_lpa_beer_3_5_to_8_5_draught": 10_000.0,
    "firm_alcohol_lpa_cider_3_5_to_8_5": 10_000.0,
    "firm_alcohol_lpa_cider_3_5_to_8_5_draught": 10_000.0,
    "firm_alcohol_lpa_non_spirits_below_3_5": 10_000.0,
    "firm_alcohol_lpa_non_spirits_below_3_5_draught": 10_000.0,
    "firm_alcohol_lpa_spirits_3_5_to_8_5": 10_000.0,
    "firm_alcohol_lpa_spirits_3_5_to_8_5_draught": 10_000.0,
    "firm_alcohol_lpa_spirits_below_3_5": 10_000.0,
    "firm_alcohol_lpa_spirits_below_3_5_draught": 10_000.0,
    "firm_alcohol_lpa_wine_and_other_fermented_3_5_to_8_5": 10_000.0,
    "firm_alcohol_lpa_wine_and_other_fermented_3_5_to_8_5_draught": 10_000.0,
    "firm_alcohol_production_hectolitres": 10_000.0,
    "firm_alcohol_small_producer": True,
    "firm_alcohol_wine_easement_litres": 10_000.0,
    "firm_alcohol_wine_easement_lpa": 10_000.0,
    "firm_apd_passengers_band_a_higher": 10_000.0,
    "firm_apd_passengers_band_a_reduced": 10_000.0,
    "firm_apd_passengers_band_a_standard": 10_000.0,
    "firm_apd_passengers_band_b_higher": 10_000.0,
    "firm_apd_passengers_band_b_reduced": 10_000.0,
    "firm_apd_passengers_band_b_standard": 10_000.0,
    "firm_apd_passengers_band_c_higher": 10_000.0,
    "firm_apd_passengers_band_c_reduced": 10_000.0,
    "firm_apd_passengers_band_c_standard": 10_000.0,
    "firm_apd_passengers_domestic_higher": 10_000.0,
    "firm_apd_passengers_domestic_reduced": 10_000.0,
    "firm_apd_passengers_domestic_standard": 10_000.0,
    "firm_applies_partial_exemption_de_minimis": False,
    "firm_apprenticeship_levy_allowance_share": 0.5,
    "firm_bank_levy_allowance_share": 0.5,
    "firm_bank_levy_long_term_liabilities": 10_000.0,
    "firm_bank_levy_short_term_liabilities": 10_000.0,
    "firm_bank_surcharge_allowance_share": 0.5,
    "firm_betting_exchange_commission": 10_000.0,
    "firm_capex_main_pool_new": 10_000.0,
    "firm_capex_main_pool_new_for_leasing": 10_000.0,
    "firm_capex_main_pool_used": 10_000.0,
    "firm_capex_special_rate_new": 10_000.0,
    "firm_capex_special_rate_used": 10_000.0,
    "firm_capex_structures": 10_000.0,
    "firm_casino_gross_gaming_yield": 10_000.0,
    "firm_casino_premises": 3,
    "firm_ccl_electricity_kwh": 10_000.0,
    "firm_ccl_gas_kwh": 10_000.0,
    "firm_ccl_lpg_kg": 10_000.0,
    "firm_ccl_other_kg": 10_000.0,
    "firm_chargeable_share_purchases": 10_000.0,
    "firm_cigarette_retail_value": 10_000.0,
    "firm_cigarette_sticks": 10_000.0,
    "firm_cigars_kg": 10_000.0,
    "firm_claims_employment_allowance": True,
    "firm_class_1a_benefits": 10_000.0,
    "firm_connected_companies_rd_expenditure": 10_000.0,
    "firm_connected_companies_total_relevant_expenditure": 10_000.0,
    "firm_cps_coal_gj": 10_000.0,
    "firm_cps_gas_kwh": 10_000.0,
    "firm_cps_lpg_kg": 10_000.0,
    "firm_creative_core_expenditure": 10_000.0,
    "firm_creative_relief_type": "NONE",
    "firm_creative_uk_core_expenditure": 10_000.0,
    "firm_creative_uk_vfx_expenditure": 10_000.0,
    "firm_deductions_allowance_share": 0.5,
    "firm_disposal_proceeds_full_expensing": 10_000.0,
    "firm_disposal_proceeds_main_pool": 10_000.0,
    "firm_diverted_profits": 10_000.0,
    "firm_egl_allowance_share": 0.5,
    "firm_egl_receipts_before_allowance": 10_000.0,
    "firm_employees": 100,
    "firm_employees_above_auto_enrolment_upper_limit": 3,
    "firm_employees_below_auto_enrolment_earnings_trigger": 3,
    "firm_employees_below_secondary_threshold": 3,
    "firm_epl_profits": 10_000.0,
    "firm_excluded_from_flat_rate_scheme": False,
    "firm_exempt_distributions": 10_000.0,
    "firm_exempt_supplies": 10_000.0,
    "firm_financial_spread_betting_profits": 10_000.0,
    "firm_fixed_odds_betting_profits": 10_000.0,
    "firm_flat_rate_capital_goods_input_vat": 10_000.0,
    "firm_flat_rate_capital_goods_sales": 10_000.0,
    "firm_flat_rate_category": "UNSET",
    "firm_flat_rate_first_year_share": 0.5,
    "firm_flat_rate_relevant_goods_expenditure": 10_000.0,
    "firm_flat_rate_relevant_goods_supplied": True,
    "firm_flat_rate_scheme_continuing_member": True,
    "firm_group_digital_services_revenues": 10_000.0,
    "firm_group_relief_claimed": 10_000.0,
    "firm_group_relief_for_carried_forward_losses_claimed": 10_000.0,
    "firm_group_uk_digital_services_revenues": 10_000.0,
    "firm_hand_rolling_tobacco_kg": 10_000.0,
    "firm_has_climate_change_agreement": True,
    "firm_heated_tobacco_kg": 10_000.0,
    "firm_in_england": True,
    "firm_in_freeport": True,
    "firm_input_costs": 10_000.0,
    "firm_input_vat": 10_000.0,
    "firm_input_vat_attributable_to_exempt_supplies": 10_000.0,
    "firm_input_vat_attributable_to_taxable_supplies": 10_000.0,
    "firm_ipt_higher_rate_premiums": 10_000.0,
    "firm_ipt_standard_rate_premiums": 10_000.0,
    "firm_is_bank": True,
    "firm_is_charity": False,
    "firm_is_film_studio": True,
    "firm_is_industrial_property": True,
    "firm_is_limited_cost_trader": True,
    "firm_is_live_music_venue": True,
    "firm_is_non_resident_dwelling_buyer": True,
    "firm_is_pub_or_live_music_venue": True,
    "firm_is_public_body": False,
    "firm_is_rhl_property": True,
    "firm_is_single_director_company": True,
    "firm_is_sme": True,
    "firm_is_tobacco_or_vape_shop": True,
    "firm_is_wales_higher_multiplier_excluded": True,
    "firm_is_wales_retail_property": True,
    "firm_landfill_tonnes_lower_rate": 10_000.0,
    "firm_landfill_tonnes_standard_rate": 10_000.0,
    "firm_largest_property_rateable_value": 50_000.0,
    "firm_legal_form": "COMPANY",
    "firm_light_goods_vehicles": 10_000.0,
    "firm_losses_brought_forward": 10_000.0,
    "firm_lottery_ticket_sales": 10_000.0,
    "firm_low_paid_18_to_20_hours": 10_000.0,
    "firm_low_paid_18_to_20_paybill": 10_000.0,
    "firm_low_paid_apprentice_hours": 10_000.0,
    "firm_low_paid_apprentice_paybill": 10_000.0,
    "firm_low_paid_hours": 10_000.0,
    "firm_low_paid_paybill": 10_000.0,
    "firm_low_paid_under_18_hours": 10_000.0,
    "firm_low_paid_under_18_paybill": 10_000.0,
    "firm_lpg_kg": 10_000.0,
    "firm_machine_games_higher_rate_net_takings": 10_000.0,
    "firm_machine_games_lower_rate_net_takings": 10_000.0,
    "firm_machine_games_standard_rate_higher_stake_net_takings": 10_000.0,
    "firm_machine_games_standard_rate_net_takings": 10_000.0,
    "firm_main_pool_brought_forward": 10_000.0,
    "firm_main_rate_first_year_allowance_share_from_1_january": 0.5,
    "firm_months_empty": 3,
    "firm_n_associated_companies": 3,
    "firm_n_local_authorities": 3,
    "firm_n_non_residential_purchases": 3,
    "firm_n_properties": 3,
    "firm_n_residential_purchases": 3,
    "firm_natural_gas_kg": 10_000.0,
    "firm_non_banking_group_relief_claimed": 10_000.0,
    "firm_non_residential_consideration": 10_000.0,
    "firm_non_residential_lease_annual_rent": 10_000.0,
    "firm_non_residential_lease_npv": 10_000.0,
    "firm_non_trading_profits": 10_000.0,
    "firm_northern_ireland_district": "UNKNOWN",
    "firm_northern_ireland_industrial_derating": True,
    "firm_off_payroll_deemed_payments": 300_000.0,
    "firm_off_payroll_deemed_workers": 3,
    "firm_other_spread_betting_profits": 10_000.0,
    "firm_other_tobacco_kg": 10_000.0,
    "firm_partners": 3,
    "firm_paybill": 4_000_000.0,
    "firm_paybill_above_auto_enrolment_upper_limit": 10_000.0,
    "firm_paybill_below_auto_enrolment_earnings_trigger": 10_000.0,
    "firm_paybill_below_secondary_threshold": 10_000.0,
    "firm_petrol_diesel_litres": 10_000.0,
    "firm_pillar_two_excess_profit": 10_000.0,
    "firm_pillar_two_in_scope": True,
    "firm_pillar_two_multinational_excess_profit": 10_000.0,
    "firm_plastic_packaging_tonnes_chargeable": 10_000.0,
    "firm_pool_betting_profits": 10_000.0,
    "firm_property_occupied": True,
    "firm_psa_chargeable_earnings": 10_000.0,
    "firm_psa_income_tax": 10_000.0,
    "firm_qualifying_rd_expenditure": 10_000.0,
    "firm_rateable_value": 100_000.0,
    "firm_rateable_value_march_2023": 90_000.0,
    "firm_rateable_value_march_2026": 95_000.0,
    "firm_rates_on_scottish_island": True,
    "firm_rates_relief_property_class": "NONE",
    "firm_rd_in_ring_fence_trade": True,
    "firm_rd_staff_paye_nic": 10_000.0,
    "firm_rdec_paye_nic_cap_supplied": True,
    "firm_rebated_gas_oil_litres": 10_000.0,
    "firm_reduced_rated_supplies": 10_000.0,
    "firm_region": "LONDON",
    "firm_relevant_ip_profits": 10_000.0,
    "firm_relevant_paye_nic_liabilities": 10_000.0,
    "firm_remote_betting_profits": 10_000.0,
    "firm_remote_gaming_profits": 10_000.0,
    "firm_residential_consideration": 10_000.0,
    "firm_residential_flat_rate_consideration": 10_000.0,
    "firm_retail_hospitality_leisure_cap_share": 0.5,
    "firm_ring_fence_activated_allowance_brought_forward": 10_000.0,
    "firm_ring_fence_financing_costs": 10_000.0,
    "firm_ring_fence_investment_expenditure": 10_000.0,
    "firm_ring_fence_profits": 1_000_000.0,
    "firm_ring_fence_profits_supplied": True,
    "firm_ring_fence_relevant_income": 10_000.0,
    "firm_ring_fence_unactivated_allowance_brought_forward": 10_000.0,
    "firm_rpd_profits": 30_000_000.0,
    "firm_rpdt_allowance_share": 0.5,
    "firm_sba_first_year_use_share": 0.5,
    "firm_sba_qualifying_cost_brought_forward": 10_000.0,
    "firm_sba_special_tax_site_cost_brought_forward": 10_000.0,
    "firm_sba_special_tax_site_share": 0.5,
    "firm_sdil_litres_higher_rate": 2_000_000.0,
    "firm_sdil_litres_lower_rate": 2_000_000.0,
    "firm_second_largest_property_rateable_value": 30_000.0,
    "firm_sic_section": "UNKNOWN",
    "firm_small_profits_rate_excluded": False,
    "firm_special_rate_pool_brought_forward": 10_000.0,
    "firm_special_tax_site": "NONE",
    "firm_special_tax_site_employees": 10_000.0,
    "firm_special_tax_site_paybill": 10_000.0,
    "firm_special_tax_site_rates_relief_share": 0.5,
    "firm_special_tax_site_special_rate_share": 0.5,
    "firm_standard_rated_supplies": 10_000.0,
    "firm_taxable_trading_profit": 5_000_000.0,
    "firm_termination_award_recipients": 3,
    "firm_termination_awards": 300_000.0,
    "firm_total_relevant_expenditure": 10_000.0,
    "firm_trading_loss_surrendered": 10_000.0,
    "firm_turnover": 20_000_000.0,
    "firm_uk_digital_services_revenues": 10_000.0,
    "firm_uk_ets_emissions": 10_000.0,
    "firm_uk_ets_free_allocation": 10_000.0,
    "firm_uses_flat_rate_scheme": True,
    "firm_vat_voluntarily_registered": True,
    "firm_zero_rated_class_1_earnings": 10_000.0,
    "firm_zero_rated_supplies": 10_000.0,
}


# Every input the new taxes added. The skills charge sponsor is small (the
# small companies regime), and the gambling levy amounts fall in 2025-26
# onwards.
NEW_INPUTS = {
    **{
        f"firm_adt_passengers_{band}_{travel_class}": 100.0
        for band in ("domestic", "band_a", "band_b", "band_c")
        for travel_class in ("standard", "premium", "special")
    },
    "firm_aml_regulated_share": 1.0,
    "firm_economic_crime_levy_uk_revenue": 40_000_000.0,
    **{
        f"firm_ated_dwelling_years_{band}": 1.0
        for band in (
            "500k_to_1m",
            "1m_to_2m",
            "2m_to_5m",
            "5m_to_10m",
            "10m_to_20m",
            "over_20m",
        )
    },
    "firm_bingo_promotion_profits": 100_000.0,
    "firm_british_horserace_betting_profits": 1_000_000.0,
    "firm_horserace_levy_exempt_amount_share": 0.5,
    **{
        f"firm_cbam_emissions_{sector}": 100.0
        for sector in (
            "aluminium",
            "cement",
            "fertilisers",
            "hydrogen",
            "iron_and_steel",
        )
    },
    "firm_cbam_carbon_price_relief": 100.0,
    "firm_cbam_goods_import_value": 100_000.0,
    **{
        f"firm_gambling_levy_amount_{group}": 1_000_000.0
        for group in (
            "remote_and_software",
            "non_remote_betting_and_casino",
            "arcade_bingo_and_on_course",
            "lottery_pool_and_family_centre",
        )
    },
    **{
        f"firm_hgv_levy_vehicles_{band}_{euro}": 2.0
        for band in ("band_a", "band_b", "band_c")
        for euro in ("euro_6", "not_euro_6")
    },
    "firm_higher_rate_share_transfers": 1_000_000.0,
    "firm_in_small_companies_regime": True,
    "firm_skills_charge_certificates": 2.0,
    "firm_skills_charge_further_six_month_periods": 3.0,
    "firm_vaping_liquid_ml": 100_000.0,
    "firm_customs_duty_at_standard_rates": 1_000.0,
    "firm_customs_duty_at_other_rates": 300.0,
}

# firm_tax and firm_only_tax of the OLD_INPUTS firm, computed at a3563d353.
PINNED = {
    "firm_tax": {
        2016: 18_259_586,
        2017: 18_599_782,
        2018: 20_007_178,
        2019: 21_286_802,
        2020: 21_728_466,
        2021: 22_177_750,
        2022: 25_349_976,
        2023: 29_715_660,
        2024: 46_264_300,
        2025: 50_004_128,
        2026: 63_510_444,
        2027: 66_259_164,
        2028: 67_301_872,
    },
    "firm_only_tax": {
        2016: 17_799_040,
        2017: 18_138_580,
        2018: 19_548_106,
        2019: 20_829_160,
        2020: 21_271_174,
        2021: 21_682_698,
        2022: 24_811_416,
        2023: 29_218_564,
        2024: 29_671_644,
        2025: 32_089_368,
        2026: 43_683_264,
        2027: 45_184_440,
        2028: 46_225_744,
    },
}


def by_year(inputs: dict) -> dict:
    return {name: {year: value for year in YEARS} for name, value in inputs.items()}


@pytest.fixture(scope="module")
def simulation():
    return Simulation(
        situation={
            "firms": {
                "old": by_year(OLD_INPUTS),
                "new": by_year(NEW_INPUTS),
                "none": by_year({"firm_legal_form": "COMPANY"}),
            }
        }
    )


def values(simulation, variable, year) -> np.ndarray:
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# Structure


def test_input_lists_are_firm_inputs():
    variables = CountryTaxBenefitSystem().variables
    assert not set(OLD_INPUTS) & set(NEW_INPUTS)
    for name in (*OLD_INPUTS, *NEW_INPUTS):
        variable = variables[name]
        assert variable.entity.key == "firm", name
        assert not (variable.formulas or variable.adds), name
    for name in NEW_INPUTS:
        assert variables[name].hidden_input, name


def test_each_tax_is_a_term_of_the_right_totals(simulation):
    variables = simulation.tax_benefit_system.variables
    for tax in NEW_TAXES:
        assert tax in variables["firm_tax"].adds, tax
        assert tax in variables["firm_only_tax"].adds, tax
        assert tax not in variables["firm_borne_tax"].adds, tax
    assert BINGO in variables["firm_gambling_duty"].adds
    for total in ("firm_tax", "firm_only_tax", "firm_borne_tax"):
        assert BINGO not in variables[total].adds, total


# A firm with every earlier input and none of the new ones


@pytest.mark.parametrize("year", YEARS)
def test_old_inputs_pay_none_of_the_new_taxes(simulation, year):
    for tax in (*NEW_TAXES, BINGO):
        assert values(simulation, tax, year)[0] == 0, tax


@pytest.mark.parametrize("total", ("firm_tax", "firm_only_tax"))
@pytest.mark.parametrize("year", YEARS)
def test_old_inputs_give_the_totals_pinned_at_the_base(simulation, total, year):
    assert simulation.calculate(total, year)[0] == np.float32(PINNED[total][year])


# A firm with every new input


@pytest.mark.parametrize("year", YEARS)
def test_new_inputs_raise_each_total_by_its_new_taxes(simulation, year):
    new_taxes = sum(values(simulation, tax, year)[1] for tax in NEW_TAXES)
    bingo = values(simulation, BINGO, year)[1]
    firm_tax = values(simulation, "firm_tax", year)
    firm_only_tax = values(simulation, "firm_only_tax", year)
    assert firm_tax[1] - firm_tax[2] == pytest.approx(new_taxes + bingo, abs=0.05)
    assert firm_only_tax[1] - firm_only_tax[2] == pytest.approx(new_taxes, abs=0.05)


@pytest.mark.parametrize("tax", (*NEW_TAXES, BINGO))
def test_each_new_tax_is_paid_in_some_year(simulation, tax):
    assert max(values(simulation, tax, year)[1] for year in YEARS) > 0


# Reforms through firm_tax_change_total, which needs a dataset

WEIGHT = 4.0
# Each reform to a non-consumer member, its change per firm in 2027-28.
NON_CONSUMER_REFORMS = {
    # 1 dwelling-year x (20,000 - 9,750).
    "firm_annual_tax_on_enveloped_dwellings": (
        "gov.hmrc.annual_tax_on_enveloped_dwellings.annual_chargeable_amount."
        "band_1m_to_2m",
        20_000,
        10_250,
    ),
    # £1m x (2% - 1.5%).
    "firm_stamp_tax_on_shares_higher_rate": (
        "gov.hmrc.stamp_taxes_on_shares.higher_rate",
        0.02,
        5_000,
    ),
    # £40m of UK revenue is in the £36m band: 50,000 - 36,000.
    "firm_economic_crime_levy": (
        "gov.hmrc.economic_crime_levy.amount[2].amount",
        50_000,
        14_000,
    ),
    # £1m x (2.1% - 1.1%).
    "firm_gambling_levy": (
        "gov.dcms.gambling_levy.rate.remote_and_software",
        0.021,
        10_000,
    ),
    # (£1m - 0.5 x £500,000) x (20% - 10%).
    "firm_horserace_betting_levy": (
        "gov.dcms.horserace_betting_levy.rate",
        0.2,
        75_000,
    ),
    # 2 certificates x (1,480 - 480), small sponsor.
    "firm_immigration_skills_charge": (
        "gov.home_office.immigration_skills_charge.rate."
        "small_or_charitable_first_twelve_months",
        1_480,
        2_000,
    ),
    # 2 vehicles x (626 - 526).
    "firm_hgv_road_user_levy": (
        "gov.dft.hgv_road_user_levy.yearly_rate.not_euro_6.band_b",
        626,
        200,
    ),
    # Rates published for 2027-28, at the January to March 2027 rates carried
    # forward: 100 t x (10.43 + 9.36 + 1.55 + 9.85 + 10.33) - 100 of relief.
    "firm_carbon_border_adjustment_mechanism": (
        "gov.hmrc.carbon_border_adjustment_mechanism.rate_published",
        True,
        4_052,
    ),
}
CONSUMER_REFORMS = {
    # 100,000 ml / 10 ml x (3.00 - 2.20).
    "firm_vaping_products_duty": ("gov.hmrc.vaping_products_duty.rate", 3, 8_000),
    # 100 passengers x (25.49 - 15.49).
    "scottish_air_departure_tax": (
        "gov.revenue_scotland.air_departure_tax.rate.band_a.standard",
        25.49,
        1_000,
    ),
}
REFORM_PERIODS = {
    "gov.hmrc.carbon_border_adjustment_mechanism.rate_published": (
        "2027-04-06.2028-04-05"
    ),
}


def dataset(year: int) -> UKSingleYearDataset:
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [30],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [100.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1],
                "firm_weight": [WEIGHT],
                **{name: [value] for name, value in NEW_INPUTS.items()},
            }
        ),
        fiscal_year=year,
    )


def reform_of(reforms: dict) -> dict:
    return {
        path: {REFORM_PERIODS.get(path, ALWAYS): value}
        for path, value, _ in reforms.values()
    }


@pytest.fixture(scope="module")
def non_consumer_reform():
    return Microsimulation(
        dataset=dataset(2027), reform=reform_of(NON_CONSUMER_REFORMS)
    )


@pytest.mark.parametrize("tax", NON_CONSUMER_REFORMS)
def test_a_reform_moves_each_non_consumer_tax(non_consumer_reform, tax):
    change = _weighted_change(
        _firms(non_consumer_reform),
        _firms(non_consumer_reform.baseline),
        tax,
        2027,
    )
    assert change == pytest.approx(WEIGHT * NON_CONSUMER_REFORMS[tax][2], abs=0.05)


def test_the_non_consumer_reforms_reach_the_change_total(non_consumer_reform):
    expected = WEIGHT * sum(change for _, _, change in NON_CONSUMER_REFORMS.values())
    assert values(non_consumer_reform, "firm_tax_change_total", 2027) == (
        pytest.approx([expected], abs=0.5)
    )
    assert not _consumer_terms_changed(non_consumer_reform, 2027)
    assert values(non_consumer_reform, "gov_tax", 2027) == pytest.approx(
        values(non_consumer_reform.baseline, "gov_tax", 2027), abs=0.01
    )


@pytest.mark.parametrize("tax", CONSUMER_REFORMS)
def test_a_consumer_tax_reform_reaches_the_change_total_and_the_guard(tax):
    simulation = Microsimulation(
        dataset=dataset(2027), reform=reform_of({tax: CONSUMER_REFORMS[tax]})
    )
    expected = WEIGHT * CONSUMER_REFORMS[tax][2]
    assert values(simulation, "firm_tax_change_total", 2027) == pytest.approx(
        [expected], abs=0.05
    )
    assert _consumer_terms_changed(simulation, 2027)


def test_a_bingo_rate_reform_moves_firm_tax_but_not_the_change_total():
    """Up to the abolition on 1 April 2026, so 2025-26 charges 360 of 365
    days: £100,000 x 10 points x 360 / 365."""
    simulation = Microsimulation(
        dataset=dataset(2025),
        reform={"gov.hmrc.gambling_duty.bingo.rate": {"2015-01-01.2026-03-31": 0.2}},
    )
    change = _weighted_change(
        _firms(simulation), _firms(simulation.baseline), "firm_tax", 2025
    )
    # Single precision: firm_tax holds the levies too.
    assert change == pytest.approx(WEIGHT * 10_000 * 360 / 365, abs=0.5)
    assert values(simulation, "firm_tax_change_total", 2025).tolist() == [0]
    assert not _consumer_terms_changed(simulation, 2025)

from policyengine_uk.model_api import *


class firm_tax(Variable):
    label = "Firm tax liability"
    documentation = (
        "The firm's statutory liability to the firm-side taxes this model "
        "covers: corporation tax, the bank surcharge, the supplementary charge "
        "on ring fence profits, the apprenticeship levy, employer National "
        "Insurance (secondary Class 1 after the Employment Allowance, "
        "off-payroll secondary Class 1, Class 1A on benefits in kind and on "
        "termination awards, and Class 1B), income tax under PAYE settlement "
        "agreements, business rates, the Crossrail business rate supplement, "
        "VAT, the soft "
        "drinks industry levy, the plastic packaging tax, the residential "
        "property developer tax, the digital services tax, the energy profits "
        "levy, the bank levy, the electricity generator levy, landfill tax and "
        "the aggregates levy with their Scottish and Welsh counterparts "
        "(Scottish landfill tax, landfill disposals tax and Scottish aggregates "
        "tax), carbon price support, the land transaction taxes on "
        "non-residential land and dwellings (Stamp Duty Land Tax, Land and "
        "Buildings Transaction Tax and Land Transaction Tax), the domestic and "
        "multinational top-up taxes, vehicle excise duty on vans, vehicle "
        "excise duty on heavy goods vehicles and on cars as supplied by the "
        "firm, the heavy goods vehicle road user levy, stamp taxes on shares (the 0.5% charge "
        "on purchases and the 1.5% charge on transfers into depositary receipt "
        "and clearance services), stamp duty on bearer instruments, the annual tax on enveloped dwellings, air "
        "passenger duty and, from 2027-28, Scottish air departure tax, "
        "diverted profits tax and, from 2026-27, the corporation tax charge on "
        "unassessed transfer pricing profits that replaces it, the carbon "
        "border adjustment mechanism, vaping products duty, the economic crime "
        "levy, the immigration skills charge, the statutory gambling levy and "
        "the horserace betting levy (paid to the Gambling Commission and the "
        "Horserace Betting Levy Board), from 2021-22 customs duty as supplied "
        "by the firm, alcohol and tobacco duty on the "
        "products the firm releases at the excise duty point, and the gambling "
        "duties it pays as operator, bingo duty included, the corporation tax "
        "charges outside the main computation "
        "(firm_corporation_tax_other_charges: the CFC charge, close company "
        "charges on loans and benefits to participators, restitution "
        "interest, the policyholders' rate and the three REIT charges) and the "
        "income tax and inheritance tax charges on the firm "
        "(firm_other_hmrc_charges: registered pension scheme charges and "
        "inheritance tax on close company transfers), less R&D tax credits "
        "paid out to the firm (R&D expenditure "
        "credit above its corporation tax, and the payable credit for "
        "loss-making SMEs: every SME claiming the SME scheme before April 2024, "
        "and R&D-intensive SMEs from then), and the creative industry credits "
        "paid out (Audio-Visual and Video Games Expenditure Credits above "
        "corporation tax, and theatre, orchestra and museums tax credits), the "
        "land remediation tax credit, and repayments of earlier years' tax "
        "from carrying back a trading loss, a terminal loss, a ring fence "
        "decommissioning loss or an oil field loss under petroleum revenue "
        "tax. This "
        "is liability, not incidence: summed over firms with firm_weight it is "
        "a receipts measure that must not be added to gov_tax, whose household "
        "terms already include employer National Insurance, VAT, business "
        "rates, and alcohol, tobacco and gambling duties (bingo duty included) "
        "as incidence. It holds "
        "no tax on the profits of sole traders and partnerships: their owners "
        "pay income tax and Class 2 and 4 National Insurance on them as "
        "self_employment_income on the household side, and "
        "firm_owner_personal_tax gives an illustrative figure outside every "
        "firm total."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "corporation_tax",
        "bank_surcharge",
        "supplementary_charge",
        "apprenticeship_levy",
        "firm_employer_ni",
        "firm_class_1a_ni",
        "firm_off_payroll_employer_ni",
        "firm_termination_award_class_1a_ni",
        "firm_class_1b_ni",
        "firm_paye_settlement_tax",
        "firm_business_rates",
        "firm_crossrail_business_rate_supplement",
        "soft_drinks_industry_levy",
        "plastic_packaging_tax",
        "residential_property_developer_tax",
        "digital_services_tax",
        "energy_profits_levy",
        "firm_property_transaction_tax",
        "firm_vat",
        "bank_levy",
        "electricity_generator_levy",
        "landfill_tax",
        "aggregates_levy",
        "carbon_price_support",
        "firm_domestic_top_up_tax",
        "air_passenger_duty",
        "diverted_profits_tax",
        "unassessed_transfer_pricing_profits_charge",
        "firm_alcohol_duty",
        "firm_tobacco_duty",
        "scottish_landfill_tax",
        "landfill_disposals_tax",
        "scottish_aggregates_tax",
        "firm_multinational_top_up_tax",
        "firm_vehicle_excise_duty",
        "firm_hgv_vehicle_excise_duty",
        "firm_car_vehicle_excise_duty",
        "firm_stamp_tax_on_shares",
        "firm_corporation_tax_other_charges",
        "firm_other_hmrc_charges",
        "firm_gambling_duty",
        "firm_annual_tax_on_enveloped_dwellings",
        "firm_stamp_tax_on_shares_higher_rate",
        "firm_stamp_duty_on_bearer_instruments",
        "firm_vaping_products_duty",
        "firm_economic_crime_levy",
        "firm_gambling_levy",
        "firm_horserace_betting_levy",
        "firm_immigration_skills_charge",
        "firm_hgv_road_user_levy",
        "firm_carbon_border_adjustment_mechanism",
        "scottish_air_departure_tax",
        "firm_customs_duty",
    ]
    subtracts = [
        "firm_rdec_excess_payable",
        "firm_rd_payable_credit",
        "firm_creative_expenditure_credit_payable",
        "firm_cultural_payable_credit",
        "firm_land_remediation_tax_credit",
        "firm_trading_loss_carry_back_repayment",
        "firm_terminal_loss_carry_back_repayment",
        "firm_ring_fence_decommissioning_repayment",
        "firm_petroleum_revenue_tax_repayment",
    ]

from policyengine_uk.model_api import *


class firm_only_tax(Variable):
    label = "Firm-only tax liability"
    documentation = (
        "The part of a firm's tax liability set by rules that only the firm "
        "side models, so that a reform to them reaches households through "
        "firm_tax_incidence without counting a change twice: corporation tax, "
        "the bank surcharge, the supplementary charge on ring fence profits, "
        "the apprenticeship levy, business rates, the Crossrail business rate "
        "supplement, Class 1A on termination "
        "awards, Class 1B, income tax under PAYE settlement agreements, the soft drinks industry levy, the plastic packaging "
        "tax, the residential property developer tax, the digital services tax, "
        "the energy profits levy, the bank levy, the electricity generator "
        "levy, landfill tax and the aggregates levy with their Scottish and "
        "Welsh counterparts, carbon price support, the land transaction taxes "
        "on non-residential land and dwellings, the domestic and multinational "
        "top-up taxes, vehicle excise duty on vans, vehicle excise duty on "
        "heavy goods vehicles as supplied by the firm, the heavy goods vehicle "
        "road user levy, stamp taxes on shares at 0.5% and 1.5%, stamp "
        "duty on bearer instruments, the annual "
        "tax on enveloped dwellings, air passenger duty, Scottish air departure "
        "tax, diverted profits tax and the corporation tax charge on "
        "unassessed transfer pricing profits, the carbon border adjustment "
        "mechanism, vaping products duty, the economic crime levy, the "
        "immigration skills charge, the statutory gambling levy, the "
        "horserace betting levy, customs duty, firm_corporation_tax_other_charges "
        "and firm_other_hmrc_charges, less R&D, creative industry and land "
        "remediation tax credits paid out to the firm and repayments from "
        "carrying back a trading loss, a terminal loss, a ring fence "
        "decommissioning loss or an oil field loss under petroleum revenue "
        "tax. "
        "The policyholders' rate tax in firm_corporation_tax_other_charges "
        "reads the household savings basic rate, but it is charged on a life "
        "company's policyholder profits, which no household variable holds, "
        "so a reform to that rate is counted once. "
        "Class 1A on termination awards and "
        "Class 1B and the PAYE settlement tax have no household-side "
        "counterpart, so they belong here. "
        "Off-payroll secondary Class 1 and Class 1A on benefits in kind are "
        "left out with the rest of employer National Insurance. Household "
        "ni_employer has no off-payroll base, so a change to the off-payroll "
        "rules currently reaches no household; a deemed worker's pay may "
        "already be in survey employment income, so whether to add it here "
        "waits for the firm dataset contract. Employer National Insurance rates "
        "and thresholds, and VAT rates, reach households through ni_employer "
        "and vat on the household side, so they are left out. Alcohol, tobacco "
        "and gambling duties, bingo duty included, are left out for the same "
        "reason: household alcohol_duty, tobacco_duty and gambling_duty read "
        "the same rates on the same goods and bets. A small producer relief "
        "reform, or one to the casino bands of gaming duty, therefore reaches "
        "no household. Vehicle excise duty on cars as supplied by the firm is "
        "left out too: the car rates are household parameters that household "
        "vehicle_excise_duty reads, and a supplied amount never differs "
        "between baseline and reform. The statutory gambling levy and the horserace betting "
        "levy are not duties and no household rule reads their rates, so they "
        "are in, as is customs duty, which no household rule reads either. The "
        "Employment Allowance is left out too: firm_tax_change_total subtracts "
        "its full change, which with the gross change in ni_employer counts the "
        "change in what firms pay. firm_tax_change_total also adds the change "
        "in firm VAT from VAT rules other than the rates, with the rates held "
        "at baseline."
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
        "firm_business_rates",
        "firm_crossrail_business_rate_supplement",
        "firm_termination_award_class_1a_ni",
        "firm_class_1b_ni",
        "firm_paye_settlement_tax",
        "soft_drinks_industry_levy",
        "plastic_packaging_tax",
        "residential_property_developer_tax",
        "digital_services_tax",
        "energy_profits_levy",
        "bank_levy",
        "electricity_generator_levy",
        "landfill_tax",
        "aggregates_levy",
        "carbon_price_support",
        "firm_property_transaction_tax",
        "firm_domestic_top_up_tax",
        "air_passenger_duty",
        "diverted_profits_tax",
        "unassessed_transfer_pricing_profits_charge",
        "scottish_landfill_tax",
        "landfill_disposals_tax",
        "scottish_aggregates_tax",
        "firm_multinational_top_up_tax",
        "firm_vehicle_excise_duty",
        "firm_hgv_vehicle_excise_duty",
        "firm_stamp_tax_on_shares",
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
        "firm_corporation_tax_other_charges",
        "firm_other_hmrc_charges",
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

from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_deductible_costs(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm deductible modelled costs other than employer National Insurance on pay"
    )
    documentation = (
        "The modelled taxes and statutory costs a firm deducts in working out "
        "its trading profits (Corporation Tax Act 2009 s.54), other than "
        "employer National Insurance on pay (firm_deductible_employer_ni), "
        "less the Employment Allowance. Leaves out taxes charged on profits "
        "or not deductible by statute or case law: corporation tax and its "
        "supplements, the residential property developer tax, the energy "
        "profits and electricity generator levies, the bank levy, diverted "
        "profits tax and its successor, top-up taxes, the economic crime levy "
        "(Finance Act 2022 s.54(4)), the annual tax on enveloped dwellings, "
        "land transaction and stamp taxes (capital), VAT, protective awards "
        "and penalties, firm_corporation_tax_other_charges and "
        "firm_other_hmrc_charges. Leaves out the alcohol, tobacco and gambling duties, "
        "which the household side passes wholly to consumers. A memo used by "
        "the corporation tax feedback (firm_deductible_cost_change)."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/54"
    adds = [
        "firm_termination_award_class_1a_ni",
        "firm_class_1b_ni",
        "firm_paye_settlement_tax",
        "apprenticeship_levy",
        "firm_business_rates",
        "firm_crossrail_business_rate_supplement",
        "soft_drinks_industry_levy",
        "plastic_packaging_tax",
        "digital_services_tax",
        "landfill_tax",
        "aggregates_levy",
        "carbon_price_support",
        "scottish_landfill_tax",
        "landfill_disposals_tax",
        "scottish_aggregates_tax",
        "air_passenger_duty",
        "scottish_air_departure_tax",
        "firm_vehicle_excise_duty",
        "firm_vaping_products_duty",
        "firm_gambling_levy",
        "firm_horserace_betting_levy",
        "firm_immigration_skills_charge",
        "firm_hgv_road_user_levy",
        "firm_carbon_border_adjustment_mechanism",
        "firm_customs_duty",
        "firm_borne_tax",
        "firm_minimum_wage_cost",
        "firm_auto_enrolment_employer_contribution",
        "firm_statutory_payments_net_cost",
        "firm_packaging_epr_fee",
        "firm_statutory_redundancy_pay",
        "firm_guarantee_pay",
        "firm_suspension_pay",
        "firm_redundancy_time_off_pay",
        "firm_agricultural_wage_cost",
        "firm_statutory_levies",
        "firm_statutory_fees",
    ]
    subtracts = ["employment_allowance"]

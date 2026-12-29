from policyengine_uk.model_api import *


class hbai_benefits(Variable):
    label = "HBAI-included benefits"
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "child_benefit",
        "guardians_allowance",
        "esa_income",
        "esa_contrib",
        "housing_benefit",
        "income_support",
        "jsa_income",
        "jsa_contrib",
        "pension_credit",
        "universal_credit",
        "working_tax_credit",
        "child_tax_credit",
        # State-cash inclusion follows DWP's general HBAI income definition;
        # payment-specific survey imputation and weekly allocation are not verified.
        # https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2022/households-below-average-income-series-quality-and-methodology-information-report-fye-2022#income-definition
        "tax_credit_covid_support_payment",
        "attendance_allowance",
        "afcs",
        "bsp",
        "war_widows_pension",
        "widowed_parents_allowance",
        "carers_allowance",
        "dla",
        "iidb",
        "incapacity_benefit",
        "pip",
        "adult_disability_payment",
        "child_disability_payment",
        "sda",
        "state_pension",
        "maternity_allowance",
        "statutory_sick_pay",
        "statutory_maternity_pay_received",
        "statutory_paternity_pay_received",
        "ssmg",
        "cost_of_living_support_payment",
        "northern_ireland_energy_payment",
        "ni_pip_supplementary_payment",
        "winter_fuel_allowance",
        "pawhp",
        "cold_weather_payment",
        "tax_free_childcare",
        "childcare_grant",
        "parents_learning_allowance",
        "adult_dependants_grant",
        "travel_grant",
        "disabled_students_allowance",
        "bursary_fund_16_to_19",
        "healthy_start_vouchers_in_income",
        "best_start_grant",
        "best_start_foods",
        "young_carer_grant",
        "carer_support_payment",
        "carers_allowance_supplement",
        "scottish_carer_supplement",
        "carer_additional_person_payment",
        "armed_forces_independence_payment",
        "northern_ireland_benefit_cap_payment",
        "scottish_spare_bedroom_payment",
    ]

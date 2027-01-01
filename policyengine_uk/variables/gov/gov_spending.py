from policyengine_uk.model_api import *
from policyengine_uk.programs import uprated_benefit_variables


GOV_SPENDING_VARIABLES = [
    "lifetime_isa_bonus",
    "child_benefit",
    "guardians_allowance",
    "council_tax_benefit",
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
    "sda",
    "state_pension",
    "maternity_allowance",
    "statutory_sick_pay",
    "statutory_maternity_pay_received",
    "statutory_paternity_pay_received",
    "ssmg",
    "basic_income",
    "epg_subsidy",
    "cost_of_living_support_payment",
    "energy_bills_rebate",
    "household_energy_payment",
    "winter_fuel_allowance",
    "pawhp",
    "other_public_spending_budget_change",
    "tax_free_childcare",
    "extended_childcare_entitlement",
    "universal_childcare_entitlement",
    "targeted_childcare_entitlement",
    "wales_childcare_offer",
    "care_to_learn",
    "childcare_grant",
    "parents_learning_allowance",
    "adult_dependants_grant",
    "travel_grant",
    "disabled_students_allowance",
    "bursary_fund_16_to_19",
    "dfe_education_spending",
    "dft_subsidy_spending",
    "nhs_spending",
    "healthy_start_vouchers_in_income",
    "two_child_limit_payment",
    "scottish_child_payment",
    "carer_support_payment",
    "carers_allowance_supplement",
    "scottish_carer_supplement",
    "disability_basic_income",
    "adult_disability_payment",
    "child_disability_payment",
    "best_start_grant",
    "best_start_foods",
    "child_winter_heating_payment",
    "young_carer_grant",
    "winter_heating_payment",
    "scottish_benefit_cap_mitigation",
    "scottish_young_parent_top_up",
    "tax_credit_covid_support_payment",
    "education_maintenance_allowance",
    "carer_additional_person_payment",
    "armed_forces_independence_payment",
    "northern_ireland_energy_payment",
    "cold_weather_payment",
    "low_earners_pension_payment",
    "personal_pension_relief_shortfall",
    "ni_pip_supplementary_payment",
    "northern_ireland_benefit_cap_payment",
]


class gov_spending(Variable):
    label = "government spending"
    documentation = (
        "Government spending impact in respect of this household, including "
        "each benefit uprating rate a reform sets times the benefits that rate "
        "covers, as household_benefits counts them."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(household, period, parameters):
        contrib = parameters(period).gov.contrib
        variables = list(GOV_SPENDING_VARIABLES)
        if contrib.abolish_council_tax:
            variables = [v for v in variables if v != "council_tax_benefit"]
        # household_benefits pays households these amounts, so government
        # spends them.
        uprating = contrib.benefit_uprating
        general_benefits = add(
            household, period, uprated_benefit_variables(variables, "all")
        )
        non_sp_benefits = add(
            household, period, uprated_benefit_variables(variables, "non_sp")
        )
        return (
            add(household, period, variables)
            + general_benefits * uprating.all
            + non_sp_benefits * uprating.non_sp
        )

from policyengine_uk.model_api import *


PRE_BUDGET_CHANGE_HOUSEHOLD_TAX_VARIABLES = [
    "expected_sdlt",
    "expected_ltt",
    "expected_lbtt",
    "corporate_sdlt",
    "business_rates",
    "council_tax",
    "domestic_rates_less_reliefs",
    "fuel_duty",
    "tv_licence",
    "wealth_tax",
    "non_primary_residence_wealth_tax",
    "income_tax",
    "national_insurance",
    "LVT",
    "carbon_tax",
    "vat_change",
    "capital_gains_tax",
]


class pre_budget_change_household_tax(Variable):
    value_type = float
    entity = Household
    label = "household taxes"
    documentation = "Total taxes owed by the household"
    definition_period = YEAR
    unit = GBP

    def formula(household, period, parameters):
        contrib = parameters(period).gov.contrib
        taxes = PRE_BUDGET_CHANGE_HOUSEHOLD_TAX_VARIABLES
        if contrib.abolish_council_tax:
            taxes = [tax for tax in taxes if tax != "council_tax"]
        if contrib.abolish_domestic_rates:
            taxes = [tax for tax in taxes if tax != "domestic_rates_less_reliefs"]
        return add(household, period, taxes)

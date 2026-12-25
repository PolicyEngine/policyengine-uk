from policyengine_uk.model_api import *
from policyengine_uk.utils.minimum_income_standard import minimum_income_standard_budget


class minimum_income_standard_ahc(Variable):
    value_type = float
    default_value = 0
    entity = Household
    definition_period = YEAR
    unit = GBP
    label = "Minimum Income Standard benchmark after housing costs"
    defined_for = "minimum_income_standard_research_case_is_selected"
    documentation = (
        "JRF's April 2026 weekly research budget excluding rent, childcare, council tax and water, "
        "multiplied by 52 for an annualised benchmark. This is a net budget "
        "for the explicitly selected research example. UNKNOWN returns zero "
        "as an unselected marker; selected cases support only model year 2026."
    )
    reference = (
        "https://www.jrf.org.uk/income-savings-and-debt/"
        "a-minimum-income-standard-for-the-united-kingdom-in-2026"
        "#section-33666-title"
    )

    def formula(household, period, parameters):
        return minimum_income_standard_budget(household, period, parameters, "ahc")

from policyengine_uk.model_api import *


class firm_creative_uk_core_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm creative production UK core expenditure"
    documentation = (
        "The part of firm_creative_core_expenditure on goods or services used "
        "or consumed in the UK (CTA 2009 s.1179AB)."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1179AB"

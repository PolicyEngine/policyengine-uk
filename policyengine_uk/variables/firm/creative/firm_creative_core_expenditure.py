from policyengine_uk.model_api import *


class firm_creative_core_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm creative production core expenditure"
    documentation = (
        "Core expenditure in the year on the production in firm_creative_relief_type: "
        "pre-production, principal photography and post-production for film "
        "and television (CTA 2009 s.1179DS), design, production and testing "
        "for games (s.1179FK), and the production, concert or exhibition "
        "costs for the cultural reliefs. Leave out expenditure on which the "
        "company could claim R&D relief."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1179DS"

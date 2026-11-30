from policyengine_uk.model_api import *


class ni_housing_benefit_size_criteria_payment_disqualifying_move(Variable):
    value_type = bool
    entity = BenUnit
    label = "Move ends Northern Ireland Housing Benefit size criteria mitigation"
    documentation = (
        "Whether a move within the social sector left the same or more spare "
        "bedrooms and took place without management transfer status under "
        "the original moving restriction."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/nisr/2017/35/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2022/32/made",
    )

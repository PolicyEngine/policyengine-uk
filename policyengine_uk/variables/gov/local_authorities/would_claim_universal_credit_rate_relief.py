from policyengine_uk.model_api import *


class would_claim_universal_credit_rate_relief(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Rate Relief with Universal Credit"
    documentation = (
        "Whether a Northern Ireland family on Universal Credit would claim "
        "Rate Relief if eligible. It needs its own claim to the Department of "
        "Finance (regulation 3), so not every family on Universal Credit gets "
        "it. Defaults to true for the whole year. Enter false for no claim, "
        "or supply the actual annual universal_credit_rate_relief for a partial claim."
    )
    definition_period = YEAR
    default_value = True
    reference = "https://www.legislation.gov.uk/nisr/2017/184/regulation/3"

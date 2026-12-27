from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_day_nursery(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is a day nursery"
    documentation = (
        "Whether the firm's property in Scotland is used wholly or mainly "
        "as a day nursery (the Non-Domestic Rates (Day Nursery Relief) "
        "(Scotland) Regulations 2018). Applies to all the firm's "
        "properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/65",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )

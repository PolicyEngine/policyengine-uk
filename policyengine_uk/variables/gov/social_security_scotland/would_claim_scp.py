from policyengine_uk.model_api import *


class would_claim_scp(Variable):
    value_type = bool
    entity = Person
    label = "Would claim Scottish Child Payment for this child"
    documentation = (
        "Whether the responsible adult would claim Scottish Child Payment "
        "for this child. An input can supply the decision for each child "
        "and year. The model assumes take-up when no input supplies a "
        "decision."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2020/351/regulation/18",
        "https://www.gov.scot/publications/take-up-rates-scottish-benefits-2024/pages/3/",
    )
    default_value = True

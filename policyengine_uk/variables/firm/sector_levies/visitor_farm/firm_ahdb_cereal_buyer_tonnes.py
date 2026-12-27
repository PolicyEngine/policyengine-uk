from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_cereal_buyer_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: tonnes of cereal buyer"
    documentation = (
        "Tonnes of UK-grown cereal the firm buys from the grower (the cereal "
        "buyer levy) in the model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",)

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_oilseed_grower_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: tonnes of oilseed grower"
    documentation = (
        "Tonnes of UK-grown oilseed the firm sells as grower (the oilseed levy, "
        "deducted by the buyer and paid over) in the model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",)

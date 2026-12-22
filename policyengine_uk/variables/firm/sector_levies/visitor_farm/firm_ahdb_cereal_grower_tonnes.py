from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_cereal_grower_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: tonnes of cereal grower"
    documentation = (
        "Tonnes of UK-grown cereal the firm sells as grower (the cereal grower "
        "levy, deducted by the buyer from the price and paid over, or paid "
        "directly where the buyer is outside the UK) in the model year. "
        "Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",)

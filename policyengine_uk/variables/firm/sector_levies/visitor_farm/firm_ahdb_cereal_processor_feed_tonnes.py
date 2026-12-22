from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_cereal_processor_feed_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: tonnes of cereal processor feed"
    documentation = (
        "Tonnes of UK-grown cereal the firm processes into animal feedingstuffs "
        "(the processor levy; not cereal processed by or for its grower) in the "
        "model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",)

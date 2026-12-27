from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_cereal_processor_other_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: tonnes of cereal processor other"
    documentation = (
        "Tonnes of UK-grown cereal the firm processes other than into "
        "feedingstuffs (human food or industrial use; the processor levy) in "
        "the model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/3",)

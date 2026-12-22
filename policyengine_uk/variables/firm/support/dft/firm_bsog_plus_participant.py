from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_plus_participant(Variable):
    value_type = bool
    entity = Firm
    label = "Firm takes part in BSOG+"
    documentation = "Whether the firm takes part in the Bus Service Operators Grant Plus: operators that declared to DfT by 31 July 2023, not section 19 permit holders only, and not Greater Manchester or West Midlands only operators. Read by firm_bsog_plus_receipt. Defaults to false."
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.gov.uk/government/publications/bus-service-operators-grant-plus/how-the-bus-service-operators-grant-plus-bsog-works"

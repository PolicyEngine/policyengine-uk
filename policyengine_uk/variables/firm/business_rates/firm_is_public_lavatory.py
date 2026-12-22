from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_public_lavatory(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property consists of public lavatories"
    documentation = (
        "Whether the firm's property in England consists wholly or mainly "
        "of public lavatories (LGFA 1988 Schedule 4ZA paragraph 7). Applies "
        "to all the firm's properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA"

from policyengine_uk.model_api import *


class firm_in_freeport(Variable):
    value_type = bool
    entity = Firm
    label = "Firm operates in a freeport"
    documentation = (
        "Deprecated: no rule reads it. Use firm_special_tax_site, which says "
        "which freeport or investment zone tax site the firm's relieved "
        "activity is in, with the share and count inputs for each relief."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False

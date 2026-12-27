from policyengine_uk.model_api import *


class firm_automatic_compensation_signatory(Variable):
    value_type = bool
    entity = Firm
    label = "Firm has signed the Ofcom automatic compensation code"
    documentation = (
        "Whether the firm, as a broadband or landline provider, has signed "
        "the voluntary automatic compensation code agreed with Ofcom. "
        "Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True

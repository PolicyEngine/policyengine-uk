from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_in_england(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is in England"
    documentation = "Whether the firm's property is in England. A firm_region of Wales, Scotland or Northern Ireland overrides it: each of those follows its own rules (Northern Ireland a regional plus a district rate on net annual value)."
    definition_period = YEAR
    hidden_input = True
    default_value = True

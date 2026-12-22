from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_other_exempt_transactions(Variable):
    value_type = int
    entity = Firm
    label = "Number of the firm's non-residential transactions exempt under charities, special tax site or other reliefs"
    documentation = (
        "How many of the firm_n_non_residential_purchases transactions are "
        "exempt in full under the reliefs given in "
        "firm_other_exempt_consideration. The other transactions share the "
        "rest of the consideration and rent. Defaults to 0; negative values "
        "count as 0. Where an exempt amount (this or "
        "firm_n_group_relief_transactions) is positive, the two counts "
        "together are at least 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0

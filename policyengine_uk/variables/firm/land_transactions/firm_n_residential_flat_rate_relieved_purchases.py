from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_residential_flat_rate_relieved_purchases(Variable):
    value_type = int
    entity = Firm
    label = "Number of the firm's dwelling purchases relieved from the SDLT flat rate"
    documentation = (
        "How many purchases firm_residential_flat_rate_relieved_consideration "
        "covers. The memo firm_residential_flat_rate_relief applies the "
        "rates to their average price. Defaults to 1; a value below 1 counts "
        "as 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1

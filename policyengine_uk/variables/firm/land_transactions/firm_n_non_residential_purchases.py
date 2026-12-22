from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_non_residential_purchases(Variable):
    value_type = int
    entity = Firm
    label = "Number of non-residential land transactions by the firm"
    documentation = (
        "How many non-residential land transactions the firm makes as "
        "purchaser in the year. The bands apply to each transaction, so the "
        "consideration, the lease net present value and the relevant rent "
        "are split equally between them. Defaults to 1; a value below 1 "
        "counts as 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1

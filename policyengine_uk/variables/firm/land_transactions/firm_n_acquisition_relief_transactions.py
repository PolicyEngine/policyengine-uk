from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_acquisition_relief_transactions(Variable):
    value_type = int
    entity = Firm
    label = "Number of the firm's non-residential transactions with acquisition relief"
    documentation = (
        "How many of the firm_n_non_residential_purchases transactions have "
        "acquisition relief (see firm_acquisition_relief_consideration). The "
        "relief applies to their average consideration. Defaults to 0; "
        "negative values count as 0, and where "
        "firm_acquisition_relief_consideration is positive a count below 1 "
        "counts as 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0

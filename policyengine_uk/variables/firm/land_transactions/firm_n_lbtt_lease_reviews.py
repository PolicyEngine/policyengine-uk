from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_lbtt_lease_reviews(Variable):
    value_type = int
    entity = Firm
    label = (
        "Number of the firm's Scottish leases with a further LBTT return in the year"
    )
    documentation = (
        "How many leases firm_lbtt_lease_review_npv covers. The rent bands "
        "apply to their average net present value. Defaults to 1; a value "
        "below 1 counts as 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1

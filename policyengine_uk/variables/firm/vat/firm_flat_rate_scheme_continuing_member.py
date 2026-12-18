from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_scheme_continuing_member(Variable):
    label = "Already in the VAT flat rate scheme"
    documentation = (
        "Whether the firm was in the flat rate scheme before this year, "
        "having joined when it was eligible. A continuing member is tested "
        "on the leaving limit and not on the lower joining limit. Set "
        "firm_uses_flat_rate_scheme as well. Defaults to false, which tests "
        "every firm as if it were joining."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M"

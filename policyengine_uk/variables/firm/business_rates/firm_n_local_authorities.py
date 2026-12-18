from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_local_authorities(Variable):
    value_type = int
    entity = Firm
    label = "Number of Welsh local authorities where the firm has property"
    documentation = (
        "Wales only. Small business rates relief goes to at most two of a "
        "ratepayer's properties in each local authority (WSI 2017/1229 art "
        "11). A firm with this number of authorities gets relief on its best "
        "two properties times this number. That is too much where the "
        "properties are spread unevenly, such as three in one authority and "
        "one in another. Used only with "
        "firm_largest_property_rateable_value."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1
    reference = "https://www.legislation.gov.uk/wsi/2017/1229"

from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_largest_property_rateable_value(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of the firm's largest property"
    documentation = (
        "The rateable value (net annual value in Northern Ireland) of the "
        "firm's largest non-domestic property. It matters only for a firm "
        "with more than one property (firm_n_properties). With it, each "
        "property gets its own multiplier and small business relief is worked "
        "out property by property; firm_rateable_value stays the total. 0, "
        "the default, means not given: the firm is treated as one property "
        "worth the total. A value that cannot be right is brought between the "
        "average of the firm's properties and their total."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2023/1250/regulation/2"

from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_n_properties(Variable):
    value_type = int
    entity = Firm
    label = "Number of non-domestic properties the firm occupies"
    documentation = (
        "How many non-domestic properties the firm occupies. Without "
        "firm_largest_property_rateable_value the model treats the firm's "
        "rateable value as one aggregate property, and this count only "
        "decides whether it can get small business relief. With that value, "
        "the firm is rated property by property."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1

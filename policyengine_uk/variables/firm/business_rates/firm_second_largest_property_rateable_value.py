from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_second_largest_property_rateable_value(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of the firm's second largest property"
    documentation = (
        "The rateable value of the firm's second largest non-domestic "
        "property. It is used only for a firm with three or more properties "
        "and firm_largest_property_rateable_value given. The third and later "
        "properties share what is left of firm_rateable_value equally. 0, the "
        "default, means not given: every property except the largest is taken "
        "to be the same size. A value that cannot be right is brought between "
        "the average of the properties other than the largest and the "
        "largest."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2023/1250/regulation/2"

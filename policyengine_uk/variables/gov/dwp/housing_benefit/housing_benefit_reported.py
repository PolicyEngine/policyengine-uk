from policyengine_uk.model_api import *


class housing_benefit_reported(Variable):
    value_type = float
    entity = Person
    label = "Reported Housing Benefit amount"
    documentation = (
        "Annual Housing Benefit reported for this person. The model defaults "
        "to zero, projects a report using the consumer price index and uses a "
        "positive family total as evidence of a claim."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

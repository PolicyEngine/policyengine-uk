from policyengine_uk.model_api import *


class firm_wales_childcare_offer_hours(Variable):
    value_type = float
    entity = Firm
    label = "Childcare Offer for Wales hours delivered"
    documentation = (
        "The number of funded Childcare Offer for Wales hours the firm "
        "delivered in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True

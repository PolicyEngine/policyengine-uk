from policyengine_uk.model_api import *


class universal_credit_reported(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit (reported)"
    documentation = (
        "Reported amount of Universal Credit. A positive household entry "
        "for the claimant or partner records a claim for that year only. "
        "Enter a continuing claim again for each year. "
        "In simulations built from data this report is not claim evidence."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

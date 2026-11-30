from policyengine_uk.model_api import *


class pension_credit_reported(Variable):
    label = "Pension Credit (reported)"
    documentation = (
        "Annual Pension Credit reported for a person. The input defaults to "
        "zero. The model uprates stored dataset values using the OBR consumer "
        "price index."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

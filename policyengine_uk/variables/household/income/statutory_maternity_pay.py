from policyengine_uk.model_api import *


class statutory_maternity_pay(Variable):
    label = "Statutory maternity pay"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = (
        "The year's pay, where it is known. An amount entered here applies to "
        "that person instead of the one the model works out from entered facts "
        "(statutory_maternity_pay_calculated). Results read "
        "statutory_maternity_pay_received."
    )
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

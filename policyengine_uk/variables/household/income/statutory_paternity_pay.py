from policyengine_uk.model_api import *


class statutory_paternity_pay(Variable):
    label = "Statutory paternity pay"
    documentation = (
        "Statutory paternity pay received in the year. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for. Enter it again for a later year it is also "
        "paid in. In a dataset it carries into later years, where this year's "
        "recipients stand for each later year's."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = (
        "The year's pay, where it is known. A nonzero amount here applies to "
        "that person instead of the one the model works out from entered facts "
        "(statutory_paternity_pay_calculated). Results read "
        "statutory_paternity_pay_received."
    )
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

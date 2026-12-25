from policyengine_uk.model_api import *
import datetime
import numpy as np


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
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

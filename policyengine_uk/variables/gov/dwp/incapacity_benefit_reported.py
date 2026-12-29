from policyengine_uk.model_api import *


class incapacity_benefit_reported(Variable):
    value_type = float
    entity = Person
    label = "Incapacity Benefit (reported)"
    documentation = (
        "The amount paid in the year, after anything that overlaps with it, "
        "such as a war widow's pension, has come off."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

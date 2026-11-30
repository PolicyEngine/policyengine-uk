from policyengine_uk.model_api import *


class statutory_maternity_pay(Variable):
    label = "Reported Statutory Maternity Pay"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = "Annual payment supplied by a dataset or situation."
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

from policyengine_uk.model_api import *


class ssmg_reported(Variable):
    label = "Sure Start Maternity Grant (reported)"
    documentation = (
        "Sure Start Maternity Grant received in the year. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for. Enter it again for a later year it is also "
        "paid in. In a dataset it carries into later years, where this year's "
        "recipients stand for each later year's."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

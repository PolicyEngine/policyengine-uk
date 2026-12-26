from policyengine_uk.model_api import *


class uc_is_in_startup_period(Variable):
    value_type = bool
    entity = Person
    label = "In a start-up period for the Universal Credit"
    documentation = (
        "Whether this person is in a start-up period, the 12 months in which "
        "regulation 62(5) sets the minimum income floor aside. It applies only "
        "to the year it is entered for. Enter it again for the next year if "
        "the 12 months run into it. The model suspends the floor throughout "
        "2020-21. In partial years it uses the ordinary annual rule. In Great "
        "Britain enter any protected period again after reassessment, including "
        "complete months left on 13 March 2020 (SI 2021/807 reg 2)."
    )
    definition_period = YEAR
    default_value = False

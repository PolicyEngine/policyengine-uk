from policyengine_uk.model_api import *


class best_start_expected_babies(Variable):
    label = "Number of babies expected in a Best Start pregnancy"
    documentation = (
        "Number of babies expected from the pregnancy for which the benefit "
        "unit claims the Pregnancy and Baby Payment before birth. Enter two "
        "or more for a multiple pregnancy. "
        "It applies only to the year it is entered for. Enter it again for "
        "any later year it is true of."
    )
    value_type = int
    default_value = 1
    entity = BenUnit
    definition_period = YEAR
    unit = "person"
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/2/paragraph/7"

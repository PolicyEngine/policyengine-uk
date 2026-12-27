from policyengine_uk.model_api import *


class best_start_expected_babies(Variable):
    label = "Number of babies expected in a Best Start pregnancy"
    documentation = (
        "Number of babies expected from the pregnancy for which the benefit "
        "unit claims the Pregnancy and Baby Payment before birth. Enter two "
        "or more for a multiple pregnancy. "
        "Enter this number only in the year of the claim. The model does "
        "not track earlier awards for the same children."
    )
    value_type = int
    default_value = 1
    entity = BenUnit
    definition_period = YEAR
    unit = "person"
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/2/paragraph/7"

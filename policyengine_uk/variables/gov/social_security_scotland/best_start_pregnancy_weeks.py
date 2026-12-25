from policyengine_uk.model_api import *


class best_start_pregnancy_weeks(Variable):
    label = "Completed weeks of pregnancy for Best Start"
    documentation = (
        "Completed weeks of pregnancy at the time represented by the "
        "household situation. Use zero when the person is not pregnant. "
        "Survey data does not presently supply this input. "
        "For the Pregnancy and Baby Payment, enter the weeks only in the "
        "year of the claim, even if the pregnancy spans two tax years. "
        "The model does not track earlier awards for the same child."
    )
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "week"
    reference = "https://www.legislation.gov.uk/ssi/2018/370/schedule/2/paragraph/2"

from policyengine_uk.model_api import *


class best_start_foods_pregnancy_paid_weeks(Variable):
    label = "Weeks of pregnancy eligible for Best Start Foods during the fiscal year"
    documentation = (
        "Number of weeks during the fiscal year when the claimant is pregnant "
        "and entitled to Best Start Foods credit. Survey data does not "
        "currently record this input. "
        "It applies only to the year it is entered for. Enter it again for "
        "any later year it is true of."
    )
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "week"
    reference = "https://www.legislation.gov.uk/ssi/2019/193/regulation/13"

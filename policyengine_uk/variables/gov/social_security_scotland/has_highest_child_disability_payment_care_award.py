from policyengine_uk.model_api import *


class has_highest_child_disability_payment_care_award(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has a Child Disability Payment care award at the highest rate"
    documentation = (
        "Set this input when Social Security Scotland awards the care component "
        "of Child Disability Payment at the highest rate."
    )
    reference = "https://www.legislation.gov.uk/ssi/2021/174/regulation/11"

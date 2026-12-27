from policyengine_uk.model_api import *


class uc_transitional_disabled_child_amount(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = 0
    label = "Disabled child addition for this child in an assessment period of a protected award"
    documentation = (
        "Enter, for the child or qualifying young person, the monthly "
        "disabled child addition included in the assessment period that "
        "starts in this month. Omit it, or enter zero, when the award does "
        "not include one."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
    )

    def formula(person, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return 0

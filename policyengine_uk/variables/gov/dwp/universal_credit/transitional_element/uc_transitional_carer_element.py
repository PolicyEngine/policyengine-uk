from policyengine_uk.model_api import *


class uc_transitional_carer_element(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = 0
    label = (
        "Carer element for this claimant in an assessment period of a protected award"
    )
    documentation = (
        "Enter, for the claimant or partner who has it, the monthly carer "
        "element included in the assessment period that starts in this month. "
        "Omit it, or enter zero, when the award does not include one. The "
        "element passing from one partner to the other is not an increase."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
    )

    def formula(person, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return 0

from policyengine_uk.model_api import *


class uc_transitional_housing_costs_element(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = 0
    label = "Housing costs element in an assessment period of a protected award"
    documentation = (
        "Enter the monthly amount included in the assessment period that "
        "starts in this month. Omit it, or enter zero, when the award does "
        "not include it. A rise reduces the transitional element, even when "
        "another element falls."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return 0

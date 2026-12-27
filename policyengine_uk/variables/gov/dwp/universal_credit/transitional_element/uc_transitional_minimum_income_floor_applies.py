from policyengine_uk.model_api import *


class uc_transitional_minimum_income_floor_applies(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = MONTH
    default_value = False
    label = "Minimum income floor applies in an assessment period of a protected award"
    documentation = (
        "True when the minimum income floor applies to a claimant in the "
        "assessment period that starts in this month, or would apply but for "
        "the start-up period. The claimant is then treated as earning at "
        "least the administrative earnings threshold. It has no effect for a "
        "claimant whose upper age limit is waived."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return False

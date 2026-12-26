from policyengine_uk.model_api import *


class uc_transitional_housing_follows_housing_benefit(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = MONTH
    default_value = False
    label = "Housing costs element follows Housing Benefit for specified or temporary accommodation"
    documentation = (
        "True when the housing costs element is included in the assessment "
        "period that starts in this month and the claimant was entitled to "
        "Housing Benefit for specified or temporary accommodation within the "
        "month ending with its first day. From 1 June 2025 that inclusion "
        "does not reduce the transitional element."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return False

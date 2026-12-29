from policyengine_uk.model_api import *


class targeted_childcare_earned_income_third_latest_assessment_period(Variable):
    value_type = float
    entity = BenUnit
    label = "earned income in the assessment period two before the latest one"
    documentation = (
        "As targeted_childcare_earned_income_latest_assessment_period, for the "
        "period two before that one. A negative amount, as by default, means "
        "there was no such period."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"

    def formula(benunit, period, parameters):
        # A report belongs to one year, so it is not carried into another.
        return benunit.filled_array(-1)

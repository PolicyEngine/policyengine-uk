from policyengine_uk.model_api import *


class targeted_childcare_earned_income_latest_assessment_period(Variable):
    value_type = float
    entity = BenUnit
    label = "earned income in the assessment period before asking for a two-year-old's place"
    documentation = (
        "The parent's earned income in the Universal Credit assessment period "
        "immediately before the request for a two-year-old's place, or a "
        "couple's combined, as Universal Credit calculates it and before the "
        "work allowance. Supply it to test the place on the regulation's "
        "assessment periods instead of on the year's earned income. Zero is a "
        "report of no earnings. A negative amount, as by default, is no report."
    )
    definition_period = YEAR
    unit = GBP
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"

    def formula(benunit, period, parameters):
        # A report belongs to one year, so it is not carried into another.
        return benunit.filled_array(-1)

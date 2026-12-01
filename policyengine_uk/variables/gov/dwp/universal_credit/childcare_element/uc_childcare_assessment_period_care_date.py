from policyengine_uk.model_api import *


class uc_childcare_assessment_period_care_date(Variable):
    value_type = int
    entity = Person
    label = "Date of childcare attributed to a Universal Credit assessment period"
    definition_period = MONTH
    unit = "date"
    documentation = (
        "Date of the childcare, as YYYYMMDD, keyed by the month in which "
        "the assessment period begins. Omit it for care that has the same "
        "age eligibility as on the first day of the assessment period."
    )

    def formula(person, period, parameters):
        return person.filled_array(0, dtype=int)

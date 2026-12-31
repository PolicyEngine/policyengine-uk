from policyengine_uk.model_api import *


class attendance_allowance_for_annual_tests(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Attendance Allowance for annual receipt tests"
    documentation = (
        "Use the paid amount in annual receipt tests when weeks are omitted "
        "or cover more than half the year. This approximates receipt when "
        "the qualifying dates are unknown. For income and totals use "
        "attendance_allowance itself."
    )
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/65"

    def formula(person, period, parameters):
        weeks = person("attendance_allowance_weeks", period)
        omitted = person.entity.get_variable("attendance_allowance_weeks").default_value
        counts = (weeks == omitted) | (weeks > WEEKS_IN_YEAR / 2)
        return where(counts, person("attendance_allowance", period), 0)

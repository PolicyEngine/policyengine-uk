from policyengine_uk.model_api import *


class sda_overlapping_benefit_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of the year with a benefit that reduces Severe Disablement Allowance"
    documentation = (
        "How many of the year's 52 weeks the person was paid State Pension, "
        "another contributory benefit or a war widow's or widower's pension. "
        "Severe Disablement Allowance is paid in full for the other weeks (SI "
        "1979/597 regulation 4(1)). Enter it where those benefits began or "
        "ended partway through the year, with a day as a seventh of a week "
        "(regulation 14). Count a week with two of them once. It applies only "
        "to the year it is entered for. Left out, it is the whole year."
    )
    definition_period = YEAR
    unit = "week"
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/14",
    )

    # For anyone left out where another person's weeks are entered.
    default_value = 52

    # A formula, though it only gives the usual value: an input without one
    # would carry a part year into later years.
    def formula(person, period, parameters):
        return person.filled_array(WEEKS_IN_YEAR)

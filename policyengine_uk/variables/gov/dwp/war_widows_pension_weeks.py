from policyengine_uk.model_api import *


class war_widows_pension_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks of War Widow's or Widower's Pension in the year"
    documentation = (
        "How many of the year's 52 weeks war_widows_pension was paid for. It "
        "reduces a full-year carer award only for those "
        "weeks (SI 1979/597 regulation 6(1); SSI 2023/302 regulation 16(2)). "
        "Enter it where the pension began or ended partway through the year. "
        "It applies only to the year it is entered for. Left out, it is the "
        "whole year. A full-year pension reduces only known award weeks. "
        "If both periods are partial, only weeks that must coincide in a "
        "52-week year count, except when Carer's Allowance uses the common "
        "end date for the award, Maternity Allowance and pension. With "
        "another overlapping benefit the pension is then left out."
    )
    definition_period = YEAR
    unit = "week"
    reference = "https://www.legislation.gov.uk/uksi/1979/597/regulation/6"

    # For anyone left out where another person's weeks are entered.
    default_value = 52

    # A formula, though it only gives the usual value: an input without one
    # would carry a part year into later years.
    def formula(person, period, parameters):
        return person.filled_array(WEEKS_IN_YEAR)

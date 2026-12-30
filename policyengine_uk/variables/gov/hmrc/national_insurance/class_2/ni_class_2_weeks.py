from policyengine_uk.model_api import *
from policyengine_uk.utils.class_2 import (
    class_2_contribution_weeks,
    class_2_weeks_within_ages,
)
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.utils.state_pension_age import day_attaining


class ni_class_2_weeks(Variable):
    value_type = int
    entity = Person
    label = "weeks of the year the person's age allows Class 2 contributions"
    documentation = (
        "Contribution weeks in the tax year from the week in which the person "
        "turns 16 to the week in which they attain pensionable age, both "
        "included (SSCBA 1992 s.11(7)). The model takes a self-employed "
        "person to trade all year, so this is every week of the year (52 or "
        "53) unless they reach one of those ages during it. Where ni_liable "
        "or is_SP_age is supplied and differs from what the date of birth "
        "gives, the supplied status holds all year. A reform that changes "
        "the ages of liability has to change this variable as well as "
        "ni_liable."
    )
    definition_period = YEAR
    unit = "week"
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/11"

    def formula(person, period, parameters):
        year = period.start.year
        annual_status = person("ni_liable", period)
        months_since_pension_age = person("months_since_state_pension_age", period)
        weeks = class_2_weeks_within_ages(
            year,
            add_months_to_yyyymmdd(birth_day(person, period), 12 * 16),
            day_attaining(months_since_pension_age, year),
        )
        status_from_birth = (person("age", period) >= 16) & (
            months_since_pension_age < 0
        )
        return where(
            annual_status == status_from_birth,
            weeks,
            annual_status * class_2_contribution_weeks(year),
        )

from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_months_to_yyyymmdd,
)
from policyengine_uk.utils.state_pension_age import pensionable_age_anniversary


class state_pension_age_date(Variable):
    value_type = int
    entity = Person
    label = "date this person attains State Pension age"
    documentation = (
        "The day on which this person attains State Pension age (pensionable "
        "age), written as a YYYYMMDD number. It is set by their date of birth: "
        "date_of_birth where given, otherwise from age and "
        "months_since_last_birthday."
    )
    definition_period = YEAR
    unit = "date"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1995/26/schedule/4",
        "https://www.legislation.gov.uk/ukpga/2014/19/section/26",
        "https://www.gov.uk/state-pension-age/y/age/1960-02-29",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.state_pension.age
        # The day of birth, read as state_pension_age reads it: the day
        # starting at or after the instant of birth (birth_instant).
        birth_date = grid_months_to_yyyymmdd(birth_instant(person, period))

        # Pensions Act 1995 Sch 4 para 1 rule (1): men born before 6 December
        # 1953 attain pensionable age at 65. Everyone else follows the
        # timetable in rules (2) to (10), which sets either an age or a day.
        male_rule = person("is_male", period) & (birth_date < p.male.born_before)
        age_rule = where(male_rule, p.male.age, p.age_by_birth_date.calc(birth_date))
        day_rule = where(male_rule, 0, p.day_by_birth_date.calc(birth_date))
        # Use the statutory day where the timetable sets one. Otherwise use
        # the anniversary at the applicable age.
        anniversary = pensionable_age_anniversary(birth_date, age_rule)
        return np.maximum(anniversary, day_rule)

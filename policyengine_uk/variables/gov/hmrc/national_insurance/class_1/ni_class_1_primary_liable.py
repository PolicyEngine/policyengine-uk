from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.utils.employee_ni import model_payday
from policyengine_uk.utils.state_pension_age import day_attaining


class ni_class_1_primary_liable(Variable):
    label = "age-liable for primary Class 1 NI on the month's payday"
    documentation = (
        "Whether this person's age allows primary (employee) Class 1 "
        "contributions on pay received in the month. Class 1 is due on "
        "earnings paid to an earner over 16 (SSCBA 1992 s.6(1)), and no "
        "primary contribution is due on earnings paid after the earner "
        "attains pensionable age (s.6(3)). The model assumes pay arrives at "
        "each month end from April to the following March, as "
        "ni_class_1_employee_additional does, and tests the person's age on "
        "that day. Where ni_liable or is_SP_age is supplied and differs from "
        "what the date of birth gives, the supplied status holds all year. A "
        "reform that changes the ages of liability has to change this variable "
        "as well as ni_liable. A full-year category A director has one annual earnings period, so "
        "also keeps the annual status."
    )
    entity = Person
    definition_period = MONTH
    value_type = bool
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/6"

    def formula(person, period, parameters):
        year = period.this_year
        annual_status = person("ni_liable", year)
        months_since_pension_age = person("months_since_state_pension_age", year)

        payday = model_payday(period)
        payday = 10_000 * payday.year + 100 * payday.month + payday.day
        sixteenth_birthday = add_months_to_yyyymmdd(birth_day(person, year), 12 * 16)
        pension_age_day = day_attaining(months_since_pension_age, year.start.year)
        liable = (sixteenth_birthday <= payday) & (payday < pension_age_day)

        # A supplied status that the date of birth does not give, and a
        # director's annual earnings period, apply to the whole year.
        status_from_birth = (person("age", year) >= 16) & (months_since_pension_age < 0)
        whole_year = annual_status != status_from_birth
        directors = parameters(
            period
        ).gov.hmrc.national_insurance.class_1.directors.full_year_category_a_2022_23
        if directors.in_effect:
            whole_year |= person("is_full_year_category_a_director", year)
        return where(whole_year, annual_status, liable)

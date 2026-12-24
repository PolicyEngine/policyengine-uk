from policyengine_uk.model_api import *


class attendance_allowance(Variable):
    value_type = float
    entity = Person
    label = "Attendance Allowance"
    documentation = (
        "Attendance Allowance at the rate of the person's category "
        "(aa_category). The person must have reached pensionable age (65 "
        "until 6 December 2018) and must not be entitled to personal "
        "independence payment, Adult Disability Payment or the care component "
        "of disability living allowance. The model reads State Pension age "
        "at the middle of the tax year (is_SP_age)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/64",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/65",
    )

    def formula(person, period, parameters):
        aa = parameters(period).gov.dwp.attendance_allowance
        old_enough = where(
            aa.requires_pensionable_age,
            person("is_SP_age", period),
            person("age", period) >= aa.minimum_age,
        )
        excluded = False
        for benefit in aa.excluding_benefits:
            excluded = excluded | (person(benefit, period) > 0)
        category = person("aa_category", period)
        categories = category.possible_values
        weekly_rate = select(
            [
                category == categories.HIGHER,
                category == categories.LOWER,
            ],
            [aa.higher, aa.lower],
            default=0,
        )
        return weekly_rate * WEEKS_IN_YEAR * (old_enough & np.logical_not(excluded))

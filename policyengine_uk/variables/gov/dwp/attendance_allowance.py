from policyengine_uk.model_api import *


class attendance_allowance(Variable):
    value_type = float
    entity = Person
    label = "Attendance Allowance"
    documentation = (
        "Attendance Allowance at the rate of the person's category "
        "(aa_category). The person must have reached pensionable age (65 "
        "until 6 December 2018). Leave out weeks of entitlement to personal "
        "independence payment, Adult Disability Payment or the care component "
        "of disability living allowance. In Northern Ireland personal "
        "independence payment counts from 2 May 2016 and Adult Disability "
        "Payment from 21 October 2024. The model reads State Pension age "
        "at the middle of the tax year (is_SP_age). Without "
        "attendance_allowance_weeks, an excluding award rules out the year. "
        "With attendance_allowance_weeks entered, the model pays that count "
        "and does not check it against other awards. It cannot model a "
        "second rate in the same year."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/64",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/65",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/64",
    )

    def formula(person, period, parameters):
        aa = parameters(period).gov.dwp.attendance_allowance
        old_enough = where(
            aa.requires_pensionable_age,
            person("is_SP_age", period),
            person("age", period) >= aa.minimum_age,
        )
        country = person.household("country", period)
        northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        excluded = np.zeros(person.count, dtype=bool)
        for benefits, applies in (
            (aa.excluding_benefits, ~northern_ireland),
            (aa.excluding_benefits_northern_ireland, northern_ireland),
        ):
            for benefit in benefits:
                # A reform can list a family's benefit, which rules out each member.
                entity = person.entity.get_variable(benefit).entity
                holder = person if entity.is_person else getattr(person, entity.key)
                excluded = excluded | (applies & (holder(benefit, period) > 0))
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
        weeks = person("attendance_allowance_weeks", period)
        omitted = person.entity.get_variable("attendance_allowance_weeks").default_value
        payable_weeks = where(
            weeks == omitted,
            where(excluded, 0, WEEKS_IN_YEAR),
            np.clip(weeks, 0, WEEKS_IN_YEAR),
        )
        return weekly_rate * payable_weeks * old_enough

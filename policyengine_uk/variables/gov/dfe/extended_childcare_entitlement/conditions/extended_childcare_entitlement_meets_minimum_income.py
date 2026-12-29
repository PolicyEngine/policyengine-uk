from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import adds_up_to, exact_amount


class extended_childcare_entitlement_meets_minimum_income(Variable):
    value_type = bool
    entity = Person
    label = "Expects the minimum income for the extended childcare entitlement"
    documentation = (
        "Whether this person expects to earn at least the minimum income over "
        "three months: 16 hours a week at their minimum wage (SI 2022/1134 "
        "reg 18). Any waiver of the minimum is applied elsewhere."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2022/1134/regulation/18"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.extended_childcare_entitlement

        sources = p.income.countable_sources
        min_wage_rate = person("minimum_wage", period)
        # Reg 18(1): expected income over the three-month relevant period must
        # be equal to or greater than the minimum weekly income (16 hours at
        # the person's minimum wage) times the number of weeks (13).
        weekly_hours = p.minimum_weekly_hours
        as_stored = (
            add(person, period, sources) / 4 >= min_wage_rate * weekly_hours * 13
        )
        # Compare over the year's four periods, to the penny: income that equals
        # the minimum in pounds and pence can come out a fraction of a penny
        # below it.
        return adds_up_to(
            [person(source, period) for source in sources],
            exact_amount(min_wage_rate) * weekly_hours * 13 * 4,
            as_stored,
        )

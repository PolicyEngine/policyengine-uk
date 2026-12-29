from policyengine_uk.model_api import *


class housing_benefit_meals_deduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit deduction for meals in the rent"
    documentation = (
        "The amount of the rent that is ineligible for Housing Benefit "
        "because it pays for meals. A fixed weekly amount applies to each "
        "person covered by the charge, by the meals provided and whether the "
        "person is 16 or over. Only meals included in eligible rent for "
        "that person count (housing_benefit_meals_in_eligible_rent)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.ineligible_charges.meals
        person = benunit.members
        meals = person("housing_benefit_meals_in_eligible_rent", period)
        provision = meals.possible_values
        # Sch 1 para 2(4): a person attains 16 on the first Monday in
        # September after their 16th birthday; annual ages cannot place that
        # date, so the age is used.
        adult = person("age", period) >= 16
        full = p.at_least_three_a_day
        partial = p.fewer_than_three_a_day
        weekly = select(
            [
                meals == provision.AT_LEAST_THREE_A_DAY,
                meals == provision.FEWER_THAN_THREE_A_DAY,
                meals == provision.BREAKFAST_ONLY,
            ],
            [
                where(adult, full.aged_16_or_over, full.under_16),
                where(adult, partial.aged_16_or_over, partial.under_16),
                p.breakfast_only,
            ],
            default=0,
        )
        return benunit.sum(weekly) * WEEKS_IN_YEAR

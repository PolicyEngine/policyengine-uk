from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.qualifying_week import qualifying_week
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def child_rate_weeks(person, period, age, use_midpoint):
    """Weeks still at the child rate for members aged at least 16 in October."""
    date = person("date_of_birth", period)
    dated = (date > 0) & is_supplied_input(person, "date_of_birth", period, date)
    # A fractional age places the birthday even without a separate date.
    dated |= (age != np.floor(age)) | use_midpoint
    name = "months_since_last_birthday"
    months = person(name, period)
    if is_supplied_input(person, name, period, months):
        entered = split_amount_rows(person, name, period, months)
        # The bare Core situation builder lacks the UK's omission masks.
        # Its default alone cannot establish a birthday in a mixed array.
        if not hasattr(person.simulation, "built_from_dataset") and not getattr(
            person.simulation, "is_over_dataset", False
        ):
            entered = months != person.get_holder(name).variable.default_value
        dated |= entered

    if not dated.any():
        return 0

    # Sch 1 para 2(4): the first September Monday strictly after the
    # birthday. Compare with both Mondays to include late birthdays last year.
    year = period.start.year
    previous = qualifying_week(year - 1, 9, 1)[0]
    september = qualifying_week(year, 9, 1)[0]
    april = qualifying_week(year, 4, 1)[0]
    sixteenth = birth_day(person, period) + 160_000
    return select(
        [
            dated & (sixteenth >= year * 10_000 + 900 + september.day),
            dated & (sixteenth >= (year - 1) * 10_000 + 900 + previous.day),
        ],
        [WEEKS_IN_YEAR, (september - april).days // 7],
        default=0,
    )


class housing_benefit_meals_deduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit deduction for meals in the rent"
    documentation = (
        "The amount of the rent that is ineligible for Housing Benefit "
        "because it pays for meals. A fixed weekly amount applies to each "
        "person covered by the charge, by the meals provided and whether the "
        "person is 16 or over. The claimant pays the adult rate at any age: "
        "the member named in is_housing_benefit_claimant, or else the entered "
        "head, or else the elder. A fractional age counts as a known "
        "birthday. If exactly one claimant is named or the ranked claimant "
        "is under 16, use the usual midpoint birthday (6 April) for other "
        "members aged 16 or 17 without a known birthday. "
        "Where a birthday is known or estimated, "
        "the family member's rate changes on the first Monday in September "
        "after turning 16. Only meals included in eligible rent for "
        "that person count (housing_benefit_meals_in_eligible_rent)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.ineligible_charges.meals
        person = benunit.members
        meals = person("housing_benefit_meals_in_eligible_rent", period)
        provision = meals.possible_values
        age = person("age", period)
        adult = age >= 16
        named = np.asarray(person("is_housing_benefit_claimant", period), dtype=bool)
        unique = benunit.project(benunit.sum(named) == 1)
        # Equal flags leave the existing head, then age, ordering intact.
        couple = np.asarray(person("is_claimant_or_partner", period), dtype=bool)
        claimant = (
            rank_members(
                person,
                period,
                np.ones(person.count, dtype=bool),
                ~(unique & named),
                ~couple,
                ~np.asarray(person("is_benunit_head", period), dtype=bool),
                -age,
            )
            == 0
        )
        adult_rate = adult | claimant
        full = p.at_least_three_a_day
        partial = p.fewer_than_three_a_day
        three = meals == provision.AT_LEAST_THREE_A_DAY
        fewer = meals == provision.FEWER_THAN_THREE_A_DAY
        weekly = select(
            [three, fewer, meals == provision.BREAKFAST_ONLY],
            [
                where(adult_rate, full.aged_16_or_over, full.under_16),
                where(adult_rate, partial.aged_16_or_over, partial.under_16),
                p.breakfast_only,
            ],
            default=0,
        )
        annual = benunit.sum(weekly) * WEEKS_IN_YEAR
        # Only a family member aged 16 or 17 on 6 October can still be
        # charged as a child despite the annual age. The claimant pays in full.
        eligible = adult & (age < 18) & (three | fewer) & ~claimant
        if not eligible.any():
            return annual
        use_midpoint = unique | benunit.project(benunit.any(claimant & ~adult))
        weeks = child_rate_weeks(person, period, age, use_midpoint)
        difference = where(
            three,
            full.aged_16_or_over - full.under_16,
            partial.aged_16_or_over - partial.under_16,
        )
        return annual - benunit.sum(eligible * weeks * difference)

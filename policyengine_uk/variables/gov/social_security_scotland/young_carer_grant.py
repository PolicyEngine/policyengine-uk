from policyengine_uk.model_api import *


class young_carer_grant(Variable):
    label = "Young Carer Grant"
    documentation = (
        "The yearly grant Social Security Scotland pays to a young carer who "
        "gives at least 208 hours of care in 13 weeks, an average of 16 hours "
        "a week, to someone on a qualifying disability benefit, and who does "
        "not get Carer's Allowance or Carer Support Payment. Carers are 16 to "
        "18 or, from 16 November 2025, 16 to 19. The model pays one grant in "
        "each fiscal year whose middle finds the carer in that age range, which "
        "also keeps to the limit of three grants for one person (four from "
        "November 2025). It takes the year's average weekly hours for those "
        "of the 13 weeks, and assumes every eligible carer applies. Only one "
        "young carer can have the grant for the same cared-for person in a "
        "year: set another_carer_has_young_carer_grant for the others. The "
        "means-tested benefits disregard the grant, and the model leaves it "
        "out of taxable income."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ssi/2019/324/contents",
        "https://www.legislation.gov.uk/uksi/2020/989/made",
    ]

    def formula(person, period, parameters):
        # The grant began on 21 October 2019 and took in 19-year-olds from 16
        # November 2025. 31 December follows both, and the amount changes only on
        # 1 April.
        p = parameters(
            f"{period.start.year}-12-31"
        ).gov.social_security_scotland.young_carer_grant
        if p.amount == 0:
            return 0
        country = person.household("country", period)
        in_scotland = country == country.possible_values.SCOTLAND
        age = person("age", period)
        in_age_range = (age >= p.min_age) & (age < p.max_age)
        hours = person("care_hours", period) * p.qualifying_weeks
        cares_enough = (hours >= p.min_hours) & person(
            "cares_for_severely_disabled_person", period
        )
        has_carer_benefit = (
            add(person, period, ["carers_allowance", "carer_support_payment"]) > 0
        )
        claimed_by_another = person("another_carer_has_young_carer_grant", period)
        eligible = (
            in_scotland
            & in_age_range
            & cares_enough
            & ~has_carer_benefit
            & ~claimed_by_another
        )
        return eligible * p.amount

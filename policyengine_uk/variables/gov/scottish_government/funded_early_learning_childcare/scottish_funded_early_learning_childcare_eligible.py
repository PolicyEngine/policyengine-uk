from policyengine_uk.model_api import *


class scottish_funded_early_learning_childcare_eligible(Variable):
    value_type = bool
    entity = Person
    label = "eligible for Scottish funded early learning and childcare"
    documentation = (
        "Whether this person is eligible for the universal age-based strand of "
        "Scotland's funded early learning and childcare (ELC) provision. Does "
        "not yet model the eligible-two-year-old strand (vulnerable / low-income "
        "children aged 2 also qualify under Part 2 of the 2014 Order). "
        "Three-year-olds qualify only once they have reached the statutory "
        "start date. Eligible for at least one of the year's terms: a child "
        "stops qualifying when it starts primary 1, so one starting in "
        "August qualifies for the summer term only. From the 2023 school "
        "year the annual age range also includes children aged five or six "
        "in October who have funded time before primary 1 "
        "(early_years_term_share_before_school)."
    )
    definition_period = YEAR
    reference = [
        "https://www.legislation.gov.uk/asp/2014/8/section/47",
        "https://www.legislation.gov.uk/asp/2014/8/section/48",
        "https://www.legislation.gov.uk/ukpga/1980/44/section/32",
        "https://www.legislation.gov.uk/ssi/2021/67/made",
        "https://www.gov.scot/publications/early-learning-childcare-statutory-guidance-july-2021/pages/8/",
    ]

    def formula(person, period, parameters):
        country = person.household("country", period)
        countries = country.possible_values
        in_scotland = country == countries.SCOTLAND

        age = person("age", period)
        # Read the age limits at the August boundary of the Scottish school year.
        p = parameters(
            f"{period.start.year}-08-01"
        ).gov.scottish_government.funded_early_learning_childcare
        start_date_reached = person(
            "scottish_funded_early_learning_childcare_start_date_reached",
            period,
        )
        eligible_three_year_old = (
            (age >= p.age.min) & (age < p.age.min + 1) & start_date_reached
        )
        eligible_older_child = (age >= p.age.min + 1) & (age < p.age.max)

        # Children and Young People (Scotland) Act 2014 s.47(2)(b): an
        # eligible pre-school child "has not commenced attendance at a
        # primary school (other than at a nursery class in such a school)".
        before_school = person("early_years_term_share_before_school", period)

        return (
            in_scotland
            & (eligible_three_year_old | eligible_older_child)
            & (before_school > 0)
        )

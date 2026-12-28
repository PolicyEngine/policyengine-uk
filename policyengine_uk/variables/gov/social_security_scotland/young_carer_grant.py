from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    add_months_to_yyyymmdd,
    birth_day,
    birth_instant_from_age,
    grid_months_to_yyyymmdd,
)


class young_carer_grant(Variable):
    label = "Young Carer Grant"
    documentation = (
        "One annual payment in Scotland assuming full take-up and age at "
        "6 October, adjusted for the two later opening dates. An entered "
        "birthday decides on those two dates. Use care_hours "
        "averaged over 13 weeks for up to three qualifying people, excluding "
        "voluntary work and disallowed contractual care. Care is assumed "
        "regular unless young_carer_grant_care_weeks is supplied. Annual "
        "carer benefits proxy the exclusion unless timing is supplied in "
        "young_carer_grant_carer_benefit_bar. A home gets one grant, for the "
        "oldest eligible carer and then the first listed, because the entries "
        "don't say whom each carer looks after. Partners who care for "
        "different people each get one where "
        "partners_care_for_same_severely_disabled_person is false and nobody "
        "else in the home is an eligible carer. If a partner is under 18, "
        "enter is_claimant_or_partner for both. For other carers in one home "
        "who look after different people, enter young_carer_grant for "
        "everyone. Applications from outside the home, "
        "spacing and lifetime limits are outside the model. "
        "A carer whose last grant was in the previous tax year can apply "
        "again a year after that application. If they reach the upper age "
        "first, enter young_carer_grant as 0 for the year, and enter it for "
        "everyone in the simulation. "
        "For UC, if gross savings include a grant received in the last 52 "
        "weeks, enter the unit's complete capital excluding the retained "
        "grant in uc_reported_capital. No saving is assumed automatically."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/4",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/5",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/6",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/7",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/10",
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/12",
        "https://www.legislation.gov.uk/uksi/2020/989/article/8/made",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.young_carer_grant
        if p.amount == 0:
            return 0
        country = person.household("country", period)
        age = person("age", period)
        # Treat age as at 6 October, six months into the tax year. The
        # grant opened on 21 October 2019 and the age extension on
        # 16 November 2025. Check the upper limit on those dates.
        year = period.start.year
        days_to_opening = {2019: 15, 2025: 41}.get(year, 0)
        under_maximum_age = age < p.maximum_age - days_to_opening / 365
        opening = {2019: 20191021, 2025: 20251116}.get(year)
        if opening is not None:
            months = person("months_since_last_birthday", period)
            inferred = grid_months_to_yyyymmdd(
                birth_instant_from_age(year, age, months)
            )
            given = person("date_of_birth", period)
            has_birthday = ((given != 0) & (given != inferred)) | (
                (age == np.floor(age)) & (months != 6)
            )
            if np.any(has_birthday):
                reaching_maximum_age = add_months_to_yyyymmdd(
                    birth_day(person, period), MONTHS_IN_YEAR * p.maximum_age
                )
                under_maximum_age = where(
                    has_birthday, reaching_maximum_age > opening, under_maximum_age
                )
        # Regulation 6: each cared-for person gets a disability benefit that
        # would qualify their carer for Carer's Allowance or carer's assistance.
        cares = (person("care_hours", period) >= p.minimum_weekly_hours) & person(
            "cares_for_severely_disabled_person", period
        )
        weeks = person("young_carer_grant_care_weeks", period)
        cares &= weeks >= p.minimum_weeks
        # An entitlement input for another person can default this flag to
        # false. Check payment and entitlement before overlap independently.
        has_carer_benefit = (
            person("is_entitled_to_carer_benefit", period)
            | (person("carers_allowance", period) > 0)
            | (person("carer_support_payment", period) > 0)
            | (person("carers_allowance_pre_overlap", period) > 0)
            | (person("carer_support_payment_pre_overlap", period) > 0)
        )
        timing = person("young_carer_grant_carer_benefit_bar", period)
        status = timing.possible_values
        has_carer_benefit = where(
            timing == status.UNKNOWN, has_carer_benefit, timing != status.CLEAR
        )
        eligible = (
            (country == country.possible_values.SCOTLAND)
            & (age >= p.minimum_age)
            & under_maximum_age
            & cares
            & ~has_carer_benefit
        )
        # Regulations 7(4), 7(5) and 10: one grant for each person cared for. The
        # entries don't say whom each carer looks after, so a home gets one grant,
        # for the oldest eligible carer and then the first listed. Partners who
        # care for different people each get theirs, unless the home has another
        # eligible carer, who could look after both and apply first.
        partner = person("is_claimant_or_partner", period)
        same = person.benunit("partners_care_for_same_severely_disabled_person", period)
        rank = person.get_rank(person.household, -age, condition=eligible)
        alone = person.household.sum(eligible) == person.benunit.sum(eligible & partner)
        return (eligible & ((rank == 0) | (partner & ~same & alone))) * p.amount

from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.utils.reform_roles import entered

FIRST_YEAR = 2019
# Applications opened on 21 October 2019. The upper age rose from 19 to 20 on
# 16 November 2025 (SSI 2025/340).
OPENINGS = {2019: 20191021, 2025: 20251116}


def opening_day(year):
    """The first day of the tax year on which the year's upper age applies."""
    return OPENINGS.get(year, year * 10000 + 406)


def assumed_application(born, period, parameters):
    """The day on which a carer with full take-up applies in the tax year, or 0.

    They apply on the first day they can, and again a year after each grant
    (reg 7(3)). Reg 7(6) allows three grants in all, and four since 16
    November 2025: one for each year of the ages covered.
    """
    day = np.zeros(born.shape, dtype=np.int64)
    last = grants = day
    for year in range(FIRST_YEAR, period.start.year + 1):
        p = parameters(
            period.offset(year - period.start.year, "year")
        ).gov.social_security_scotland.young_carer_grant
        lower = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.minimum_age)
        upper = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.maximum_age)
        again = np.where(
            last > 0, add_months_to_yyyymmdd(np.maximum(last, 10101), MONTHS_IN_YEAR), 0
        )
        day = np.maximum(np.maximum(lower, opening_day(year)), again)
        may_apply = (
            (day < upper)
            & (day < (year + 1) * 10000 + 406)
            & (grants < p.maximum_age - p.minimum_age)
        )
        day = np.where(may_apply, day, 0)
        grants = grants + may_apply
        last = np.where(day > 0, day, last)
    return day


class young_carer_grant(Variable):
    label = "Young Carer Grant"
    documentation = (
        "One annual payment in Scotland assuming full take-up. With "
        "date_of_birth or months_since_last_birthday entered, any eligible "
        "day from 6 April to 5 April counts. Otherwise use age on 6 October "
        "adjusted for the two later opening dates. Report care, residence "
        "and benefit status for the same possible application day. Annual "
        "inputs cannot establish when these conditions coincide. Use care_hours "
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
        "everyone. If a younger carer applied first for the same person, "
        "enter the date in young_carer_grant_last_application. "
        "Enter young_carer_grant_last_application to enforce a year between "
        "successful applications. An application in the tax year itself is the "
        "one that is paid in that year, whoever else in the home could apply. "
        "Otherwise the model assumes with an entered birthday that the carer "
        "applied on the first day they could and again a year after each "
        "grant, so there is none in the year of the upper age unless the last "
        "application is entered. Without a birthday, applications are on 6 "
        "October. Other applicants outside the home are outside the model. "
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
        year = period.start.year
        # Preserve the October estimate, including fractional ages and the
        # existing opening-day check, when the model inferred the birthday.
        days_to_opening = {2019: 15, 2025: 41}.get(year, 0)
        age_ok = (age >= p.minimum_age) & (age < p.maximum_age - days_to_opening / 365)
        opening = opening_day(year)
        last = person("young_carer_grant_last_application", period)
        next_year = (year + 1) * 10000 + 406
        # A successful application in this tax year is the one it pays for. In
        # 2025-26 that includes those before the upper age rose in November.
        scheme_opening = max(OPENINGS[2019], year * 10000 + 406)
        applied = (last >= scheme_opening) & (last < next_year)
        given = np.zeros(person.count, dtype=bool)
        if entered(person, "date_of_birth", period):
            given |= person("date_of_birth", period) > 0
        if entered(person, "months_since_last_birthday", period):
            # An omitted row gets six months. For whole ages that places
            # the birthday on 6 April and gives the October result anyway.
            given |= person("months_since_last_birthday", period) != 6

        if days_to_opening or given.any() or last.any():
            born = birth_day(person, period)
            upper = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.maximum_age)
            if days_to_opening:
                age_ok &= upper > opening
            # SSI 2019/324 regs 4 and 7(3). Anyone under 19 earlier in
            # 2025-26 was still under 20 on 16 November (SSI 2025/340).
            lower = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.minimum_age)
            can_apply = (lower < next_year) & (upper > opening)
            if (given & (last == 0)).any():
                assumed = assumed_application(born, period, parameters)
                can_apply = where(last == 0, assumed > 0, can_apply)
            age_ok = where(given, can_apply, age_ok)
            anniversary = add_months_to_yyyymmdd(last, MONTHS_IN_YEAR)
            age_ok &= (last == 0) | ((anniversary < upper) & (anniversary < next_year))
            age_ok |= applied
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
            & age_ok
            & cares
            & ~has_carer_benefit
        )
        # Regulations 7(4), 7(5) and 10: one grant for each person cared for. The
        # entries don't say whom each carer looks after, so a home gets one grant,
        # for the oldest eligible carer and then the first listed. Partners who
        # care for different people each get theirs, unless the home has another
        # eligible carer, who could look after both and apply first. Somebody who
        # has applied successfully comes before those who could (reg 10).
        partner = person("is_claimant_or_partner", period)
        same = person.benunit("partners_care_for_same_severely_disabled_person", period)
        rank = person.get_rank(person.household, -age, condition=eligible)
        alone = person.household.sum(eligible) == person.benunit.sum(eligible & partner)
        applied &= eligible
        first = (rank == 0) & ~person.household.any(applied)
        return (eligible & (applied | first | (partner & ~same & alone))) * p.amount

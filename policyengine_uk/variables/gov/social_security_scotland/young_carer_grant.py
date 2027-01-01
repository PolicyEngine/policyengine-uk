from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.utils.reform_roles import entered
from policyengine_uk.utils.state_pension import split_amount_rows

FIRST_YEAR = 2019
# Applications opened on 21 October 2019. The upper age rose from 19 to 20 on
# 16 November 2025 (SSI 2025/340).
OPENINGS = {2019: 20191021, 2025: 20251116}


def opening_day(year):
    """The first day of the tax year on which the year's upper age applies."""
    return OPENINGS.get(year, year * 10000 + 406)


def following_day(dates):
    """Advance YYYYMMDD anniversaries, including the last day of a month."""
    first = dates // 100 * 100 + 1
    end = add_months_to_yyyymmdd(first + 30, 0)
    return np.where(dates == end, add_months_to_yyyymmdd(first, 1), dates + 1)


def assumed_application(born, period, parameters, other=None, reported=None):
    """The day on which a carer with full take-up applies in the tax year, or 0.

    They apply on the first day they can, and again a year after each grant
    (reg 7(3)). Reg 7(6) allows three grants in all, and four since 16
    November 2025: one for each year of the ages covered.
    """
    day = np.zeros(born.shape, dtype=np.int64)
    last = grants = day
    if other is not None:
        # The scheme's first day stands for "no earlier grant" where the carer
        # turned 16 after it: no grant on that day, and none inferred later.
        sixteen = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * 16)
        first_time = (reported == OPENINGS[2019]) & (sixteen > OPENINGS[2019])
        reported = np.where(first_time, 1, reported)
        # Reg 10 leaves simultaneous claims to Ministers. Use the existing
        # oldest-first convention, then entry order for identical birthdays.
        priority = (born < born[other]) | (
            (born == born[other]) & (np.arange(len(born)) < other)
        )
        known = np.maximum(reported, reported[other])
    for year in range(FIRST_YEAR, period.start.year + 1):
        p = parameters(
            period.offset(year - period.start.year, "year")
        ).gov.social_security_scotland.young_carer_grant
        lower = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.minimum_age)
        upper = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.maximum_age)
        again = np.where(
            last > 0, add_months_to_yyyymmdd(np.maximum(last, 10101), MONTHS_IN_YEAR), 0
        )
        if other is not None:
            # Reg 7(3) allows the applicant's own anniversary. Reg 7(4)
            # includes the other partner's anniversary in the barred period.
            partner_wait = np.where(last[other] > 0, following_day(again[other]), 0)
            again = np.maximum(again, partner_wait)
        day = np.maximum(np.maximum(lower, opening_day(year)), again)
        if year == 2025:
            # SSI 2025/340 reg 2. First applications and anniversaries
            # before 16 November still count under the old limits.
            earlier = np.maximum(np.maximum(lower, 20250406), again)
            old_upper = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * 19)
            day = np.where((earlier < old_upper) & (grants < 3), earlier, day)
        may_apply = (
            (day < upper)
            & (day < (year + 1) * 10000 + 406)
            & (grants < p.maximum_age - p.minimum_age)
        )
        if other is not None:
            # Apply the same distinction before a known success.
            start = year * 10000 + 406
            recorded = (reported >= start) & (reported < start + 10000)
            anniversary = add_months_to_yyyymmdd(day, MONTHS_IN_YEAR)
            may_apply &= (
                (known < start)
                | (anniversary < known)
                | ((anniversary == known) & (reported == known))
            )
            # A reported last grant rules out later inferred grants for
            # that applicant before the year under assessment.
            if year < period.start.year:
                may_apply &= (reported == 0) | (reported >= start)
            day = np.where(recorded, reported, day)
            may_apply |= recorded
            first = (day < day[other]) | ((day == day[other]) & priority)
            may_apply &= ~may_apply[other] | first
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
        "different people each get one if both are eligible and apply strictly "
        "before all other eligible carers, including when there are no others. "
        "A reported success elsewhere in the home in the same tax year "
        "overrides this exception even if it came later. An earlier grant of "
        "another carer in the home, entered or assumed, isn't held against "
        "the partners. With both "
        "birthdays and partners_care_for_same_severely_disabled_person true, "
        "each partner can reapply on their own anniversary but must wait "
        "until the day after the other's anniversary. If both give previous "
        "dates, their past recipients are unknown and the dates are treated "
        "independently. If a partner is under 18, "
        "enter is_claimant_or_partner for both. For other carers in one home "
        "who look after different people, enter young_carer_grant for "
        "everyone. If a younger carer applied first for the same person, "
        "enter the date in young_carer_grant_last_application. "
        "Enter young_carer_grant_last_application to enforce a year between "
        "successful applications. An application in the tax year itself is the "
        "one that is paid in that year, whoever else in the home could apply. "
        "With a birthday and no reported date, assume the first eligible "
        "day and then the earliest eligible day at least a year after each "
        "grant. Ages 16 to 18 could still apply before 16 November 2025. "
        "Without a birthday, use 6 October, except for 21 October in 2019 "
        "and 16 November in 2025 for those already 19. A reported previous "
        "application can delay this estimate until its anniversary. "
        "Other applicants outside the home are outside the model. "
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
        months = "months_since_last_birthday"
        if entered(person, months, period):
            # Six supplied months place a whole-age birthday on 6 April.
            # An omitted row also holds six but keeps the October estimate.
            given |= split_amount_rows(person, months, period, person(months, period))

        application = np.full(
            person.count, max(scheme_opening, year * 10000 + 1006), dtype=np.int64
        )
        if year == 2025:
            application = np.where(age >= 19, opening, application)
        if days_to_opening or given.any() or last.any():
            born = birth_day(person, period)
            upper = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.maximum_age)
            if days_to_opening:
                age_ok &= upper > opening
            # SSI 2019/324 regs 4 and 7(3). Anyone under 19 earlier in
            # 2025-26 was still under 20 on 16 November (SSI 2025/340).
            lower = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * p.minimum_age)
            can_apply = (lower < next_year) & (upper > opening)
            age_ok = where(given, can_apply, age_ok)
            anniversary = add_months_to_yyyymmdd(last, MONTHS_IN_YEAR)
            earliest = np.maximum(np.maximum(lower, scheme_opening), anniversary)
            if year == 2025:
                # A reported anniversary before age 19 need not wait for
                # the extension. A last date alone gives no grant count.
                old_upper = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * 19)
                earliest = np.where(
                    earliest < old_upper, earliest, np.maximum(earliest, opening)
                )
            application = np.where(
                given, earliest, np.maximum(application, anniversary)
            )
            application = np.where(applied, last, application)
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
        partner = person("is_claimant_or_partner", period)
        same = person.benunit("partners_care_for_same_severely_disabled_person", period)
        qualifies = (
            (country == country.possible_values.SCOTLAND) & cares & ~has_carer_benefit
        )
        unknown = given & (last == 0)
        if unknown.any():
            assumed = assumed_application(born, period, parameters)
            # Only partners identify a shared recipient. Keep two reported
            # histories independent: neither date identifies its recipient.
            candidate = partner & same & given & qualifies
            shared = candidate & (person.benunit.sum(candidate) == 2)
            shared &= person.benunit.any(unknown & candidate)
            if shared.any():
                index = np.cumsum(shared) - 1
                other = person.benunit.sum(index * shared).astype(int) - index
                assumed[shared] = assumed_application(
                    born[shared], period, parameters, other[shared], last[shared]
                )
                unknown |= shared & ~applied
            age_ok = np.where(unknown, assumed > 0, age_ok)
            application = np.where(unknown, assumed, application)

        eligible = qualifies & age_ok
        applied &= eligible
        # A third carer could cover both recipients. Only pay both partners
        # ahead of that carer if both dates come strictly first (reg 10).
        # Compare offsets to keep adjacent dates distinct in group reductions.
        day = application - year * 10000
        pair = partner & ~same & (person.benunit.sum(eligible & partner) == 2)
        second = person.benunit.max(np.where(eligible & pair, day, 0))
        cutoff = person.household.min(np.where(pair, second, np.inf))
        early = eligible & (day <= cutoff)
        both = pair & early & (person.household.sum(early) == 2)
        both &= ~person.household.any(applied & ~both)
        rank = person.get_rank(person.household, -age, condition=eligible)
        first = (rank == 0) & ~person.household.any(applied | both)
        return (eligible & (applied | first | both)) * p.amount

from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import add_months_to_yyyymmdd, birth_day
from policyengine_uk.variables.gov.dfe.childcare_grant._tax_free_childcare import (
    LAST_PERIOD_RUNS_ON,
)
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    declares_for_part_of_year,
    is_entered_as_disabled,
    is_paid_disability_benefit_all_year,
    keeps_the_childcare_grant,
)


def _day(dates) -> np.ndarray:
    """YYYYMMDD numbers as whole days."""
    dates = np.asarray(dates, dtype=np.int64)
    months = (dates // 10_000 - 1970) * 12 + dates // 100 % 100 - 1
    first_of_month = months.astype("datetime64[M]").astype("datetime64[D]")
    return first_of_month + (dates % 100 - 1).astype("timedelta64[D]")


def _last_qualifying_day(born, age_limit) -> np.ndarray:
    """The last day of the week in which falls the 1 September following the
    birthday one year below ``age_limit``. A week starts on Sunday (SI
    2015/448 reg 2)."""
    birthday = add_months_to_yyyymmdd(born, MONTHS_IN_YEAR * (age_limit - 1))
    # A birthday on 1 September is followed by the next year's 1 September.
    year = birthday // 10_000 + (birthday % 10_000 >= 901)
    first_september = _day(year * 10_000 + 901)
    # 1 January 1970 was a Thursday, day 4 of a week that starts on Sunday.
    weekday = (first_september.astype(np.int64) + 4) % 7
    return first_september + (6 - weekday).astype("timedelta64[D]")


def share_of_year_scheme_is_open(person, period, parameters, disabled):
    """The share of the year in which the scheme is open to each child, given
    which children are disabled."""
    p = parameters(period).gov.hmrc.tax_free_childcare
    born = birth_day(person, period)
    last_day = _last_qualifying_day(
        born, where(disabled, p.age.disability, p.age.standard)
    )

    # Whole numbers throughout: single precision can't hold YYYYMMDD.
    own_start = np.zeros(person.count, dtype=np.int64)
    by_birth_date = p.start_date.by_birth_date
    for threshold, amount in zip(by_birth_date.thresholds, by_birth_date.amounts):
        own_start = np.where(born >= int(threshold), int(amount), own_start)
    own_start = _day(own_start)
    disabled_start = _day([int(p.start_date.disabled_child)])[0]
    # A disabled child is one who still qualifies on that day.
    opens_as_disabled = disabled & (last_day >= disabled_start)
    own_start = np.where(
        opens_as_disabled, np.minimum(own_start, disabled_start), own_start
    )
    # The child "and any sibling": any child living in the same household
    # when the family applies, so not before that child is born.
    born_day = _day(born)
    joins = np.maximum(own_start, born_day).astype(np.int64)
    first_day = person.household.min(joins).astype("datetime64[D]")

    year = period.start.year
    year_start = np.datetime64(f"{year}-04-06")
    next_year_start = np.datetime64(f"{year + 1}-04-06")
    # A child born once the scheme was open to them: all the spending on
    # them comes after the birth, so no days are taken off for it.
    opens = np.where(
        born_day >= own_start, year_start, np.maximum(first_day, year_start)
    )
    closes = np.minimum(last_day + np.timedelta64(1, "D"), next_year_start)
    days = (closes - opens).astype(np.int64)
    return np.maximum(days, 0) / (next_year_start - year_start).astype(np.int64)


class tax_free_childcare_child_share_of_year(Variable):
    value_type = float
    entity = Person
    label = "share of the year this child qualifies for Tax-Free Childcare by date"
    documentation = (
        "The share of the days from 6 April to 5 April on which Tax-Free "
        "Childcare is open to this child. It opened on a day that depends on "
        "the child's date of birth, and earlier for a child living with a "
        "younger or disabled child for whom it had opened (commencement "
        "regulations of 2017 and 2018). It closes on the last day of the week "
        "in which falls the 1 September following the child's 11th birthday, "
        "or 16th if disabled (SI 2015/448 reg 5). The dates of birth come "
        "from date_of_birth, or from age and months_since_last_birthday. A "
        "child born during the year keeps the days before the birth, since "
        "all the spending on them comes after it. The "
        "trial from November 2016, open only to parents recruited to it, is "
        "not modelled. The model spreads a year's childcare spending and the "
        "limit on the top-up evenly over the year, so a child gets this share "
        "of each. SI 2015/522 reg 12 shares the limit out by days when a child "
        "stops qualifying; when the scheme opened the law gave a full limit for "
        "each three-month period, on dates the model does not hold. In the family "
        "of a student with a Childcare Grant to lose, a disability benefit doesn't keep it "
        "open past the ordinary age, because declaring would end the larger grant, "
        "unless declaration periods are entered."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/448/regulation/5",
        "https://www.legislation.gov.uk/uksi/2017/578/made",
        "https://www.legislation.gov.uk/uksi/2017/750/made",
        "https://www.legislation.gov.uk/uksi/2017/1116/made",
        "https://www.legislation.gov.uk/uksi/2018/27/made",
    )

    def formula(person, period, parameters):
        entered = is_entered_as_disabled(person, period)
        on_benefit = is_paid_disability_benefit_all_year(person, period, parameters)
        student = keeps_the_childcare_grant(person, period, parameters)
        if (student & on_benefit).any():
            # Past the ordinary age only the benefit would open the scheme.
            ordinary = share_of_year_scheme_is_open(person, period, parameters, entered)
            # A child whose account ends the grant for the whole year anyway leaves
            # nothing to keep.
            ends_the_grant = (person("childcare_expenses", period) > 0) & (
                ordinary + LAST_PERIOD_RUNS_ON >= 1
            )
            student = student & ~person.benunit.any(ends_the_grant)
            on_benefit = on_benefit & ~(student & (ordinary == 0))
        share = share_of_year_scheme_is_open(
            person, period, parameters, entered | on_benefit
        )
        # A family that entered part of the year's declaration periods does not
        # count the benefits, for its own children or for others in the home.
        part_of_year = person.benunit.project(
            declares_for_part_of_year(person.benunit, period, parameters)
        )
        if not part_of_year.any():
            return share
        return where(
            part_of_year,
            share_of_year_scheme_is_open(person, period, parameters, entered),
            share,
        )

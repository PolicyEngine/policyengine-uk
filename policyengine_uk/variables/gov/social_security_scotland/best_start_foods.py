from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)


class best_start_foods(Variable):
    label = "Best Start Foods"
    documentation = (
        "Annual prepaid food credit based on family receipt "
        "of an eligible benefit, young-parent eligibility or the alternative "
        "route for children in families without access to public funds. "
        "The model prorates age-based rates over the fiscal year using the "
        "child's birth date. It treats annual qualifying circumstances as "
        "representative throughout and accepts paid pregnancy weeks. An "
        "estimated delivery date can extend the higher rate after a "
        "premature birth."
    )
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2019/193/contents",
        "https://www.legislation.gov.uk/ssi/2023/371/contents/made",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_foods
        if p.basic_rate == 0:
            return 0
        country = person.household("country", period)
        scotland = country == country.possible_values.SCOTLAND
        regular = person.benunit(
            "best_start_qualifying_benefit", period
        ) | person.benunit("best_start_qualifying_young_parent", period)
        no_public_funds = person.benunit(
            "best_start_foods_no_public_funds_eligible", period
        )
        birth = birth_instant(person, period)
        due_date = person("best_start_foods_estimated_delivery_date", period)
        due = yyyymmdd_to_grid_months(where(due_date > 0, due_date, 19700106))
        start = grid_month(period.start.year, 4)
        end = start + MONTHS_IN_YEAR
        last_lower_rate_month = birth + p.child_age_limit * MONTHS_IN_YEAR
        last_higher_rate_month = min_(
            where(due_date > 0, max_(birth, due), birth)
            + p.higher_rate_age_limit * MONTHS_IN_YEAR,
            last_lower_rate_month,
        )
        first_eligible_month = max_(birth, start)
        child_months = max_(min_(last_lower_rate_month, end) - first_eligible_month, 0)
        higher_rate_months = max_(
            min_(last_higher_rate_month, end) - first_eligible_month, 0
        )
        child_weeks = (
            (child_months + higher_rate_months * (p.higher_rate_multiplier - 1))
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
        pregnancy_weeks = clip(
            person("best_start_foods_pregnancy_paid_weeks", period), 0, WEEKS_IN_YEAR
        )
        return (
            scotland
            * p.basic_rate
            * (child_weeks * (regular | no_public_funds) + pregnancy_weeks * regular)
        )

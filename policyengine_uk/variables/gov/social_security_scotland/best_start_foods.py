from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.utils.uc_award_periods import (
    awarded_in_each_period,
    in_each_part_of_the_year,
    paid_after,
)


class best_start_foods(Variable):
    label = "Best Start Foods"
    documentation = (
        "Annual prepaid food credit based on family receipt "
        "of an eligible benefit, young-parent eligibility or the alternative "
        "route for children in families without access to public funds. "
        "The model prorates age-based rates over the fiscal year using the "
        "child's birth date. It treats annual qualifying circumstances as "
        "representative throughout, except in 2021-22, when Universal Credit "
        "counts in the two months after each month with an award, and a benefit "
        "that it opens or ends in its months and the next two, and accepts "
        "paid pregnancy weeks. An "
        "estimated delivery date can extend the higher rate after a "
        "premature birth. The scheme began on 12 August 2019, and the model "
        "reads each year's rates and income limits on 30 April. It leaves out the "
        "transitional credit until age four for children who moved from "
        "Healthy Start by 31 March 2020."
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
        benefit = person.benunit("best_start_foods_qualifying_benefit", period)
        young_parent = person.benunit(
            "best_start_foods_qualifying_young_parent", period
        )
        regular = benefit | young_parent
        no_public_funds = (
            person.benunit("best_start_foods_no_public_funds_eligible", period)
            & p.no_public_funds_route
        )
        birth = birth_instant(person, period)
        due_date = person("best_start_foods_estimated_delivery_date", period)
        due = yyyymmdd_to_grid_months(where(due_date > 0, due_date, 19700106))
        year_start = grid_month(period.start.year, 4)
        end = year_start + MONTHS_IN_YEAR
        start = max_(year_start, yyyymmdd_to_grid_months(p.start_date))
        # A child who qualifies only through a young parent has their own age
        # limit, or a later first anniversary of the estimated delivery date.
        first_anniversary = where(due_date > 0, max_(birth, due), birth) + (
            p.higher_rate_age_limit * MONTHS_IN_YEAR
        )
        young_parent_limit = min_(
            max_(
                birth + p.young_parent_child_age_limit * MONTHS_IN_YEAR,
                first_anniversary,
            ),
            birth + p.child_age_limit * MONTHS_IN_YEAR,
        )
        last_lower_rate_month = where(
            benefit | no_public_funds,
            birth + p.child_age_limit * MONTHS_IN_YEAR,
            young_parent_limit,
        )
        last_higher_rate_month = min_(first_anniversary, last_lower_rate_month)

        def child_weeks_between(start, end):
            """Weeks at the lower rate, a week at the higher rate as several."""
            first_eligible_month = max_(birth, start)
            child_months = max_(
                min_(last_lower_rate_month, end) - first_eligible_month, 0
            )
            higher_rate_months = max_(
                min_(last_higher_rate_month, end) - first_eligible_month, 0
            )
            return (
                (child_months + higher_rate_months * (p.higher_rate_multiplier - 1))
                * WEEKS_IN_YEAR
                / MONTHS_IN_YEAR
            )

        child_weeks = child_weeks_between(start, end)
        pregnancy_weeks = clip(
            person("best_start_foods_pregnancy_paid_weeks", period), 0, WEEKS_IN_YEAR
        )
        amount = (
            scotland
            * p.basic_rate
            * (child_weeks * (regular | no_public_funds) + pregnancy_weeks * regular)
        )
        # Universal Credit for some months of 2021-22: between the amount with an
        # award and the amount without one, by the child's own months.
        found = in_each_part_of_the_year(
            person, period, parameters, "best_start_foods", lambda: amount > 0
        )
        if found is None:
            return amount
        people, parts = found
        amounts = [values for _, _, values in parts]
        without, with_award = np.minimum.reduce(amounts), np.maximum.reduce(amounts)
        benunit = person.simulation.populations["benunit"]
        # Reg. 6(4): another benefit counts on its own days and for eight weeks.
        awarded = awarded_in_each_period(benunit, period, parameters)
        qualifies = [
            values > without for _, length, values in parts for _ in range(length)
        ]
        by_award = [q & benunit.project(on) for q, on in zip(qualifies, awarded)]
        by_other = [q & ~on for q, on in zip(qualifies, by_award)]
        paid = [
            after_award | other | after_other
            for after_award, other, after_other in zip(
                paid_after(by_award), by_other, paid_after(by_other)
            )
        ]
        weeks = sum(
            on
            * (
                child_weeks_between(year_start + number, year_start + number + 1)
                + pregnancy_weeks / MONTHS_IN_YEAR
            )
            for number, on in enumerate(paid)
        )
        year = child_weeks + pregnancy_weeks
        share = where(year > 0, weeks / where(year > 0, year, 1), 0)
        return where(people, without + (with_award - without) * share, amount)

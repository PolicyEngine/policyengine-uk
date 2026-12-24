from policyengine_uk.model_api import *
from policyengine_uk.utils.best_start_foods import (
    best_start_foods_terms,
    receives_best_start_foods_benefit,
)
from policyengine_uk.utils.dates import birth_instant, yyyymmdd_to_grid_months


class best_start_foods(Variable):
    label = "Best Start Foods"
    documentation = (
        "Annual prepaid food credit based on family receipt "
        "of an eligible benefit, young-parent eligibility or the alternative "
        "route for children in families without access to public funds. "
        "The model prorates age-based rates over the fiscal year using the "
        "child's birth date. The scheme began on 12 August 2019, its rate rose "
        "on 1 August 2021 and its income limits ended on 26 February 2024: "
        "each part of those years has its own terms. It treats annual "
        "qualifying circumstances as "
        "representative throughout and accepts paid pregnancy weeks, which it "
        "spreads evenly over the time the scheme ran in the year. An "
        "estimated delivery date can extend the higher rate after a "
        "premature birth. In 2019-20 a family that reports Healthy Start "
        "vouchers, which the scheme replaced, keeps those instead."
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
        parts = [
            part
            for part in best_start_foods_terms(person, parameters, period)
            if part[2].basic_rate != 0
        ]
        if not parts:
            return 0
        country = person.household("country", period)
        scotland = country == country.possible_values.SCOTLAND
        benunit = person.benunit
        young_parent = benunit("best_start_qualifying_young_parent", period)
        no_public_funds = benunit("best_start_foods_no_public_funds_eligible", period)
        birth = birth_instant(person, period)
        due_date = person("best_start_foods_estimated_delivery_date", period)
        due = yyyymmdd_to_grid_months(where(due_date > 0, due_date, 19700106))
        last_lower_rate_month = birth + p.child_age_limit * MONTHS_IN_YEAR
        last_higher_rate_month = min_(
            where(due_date > 0, max_(birth, due), birth)
            + p.higher_rate_age_limit * MONTHS_IN_YEAR,
            last_lower_rate_month,
        )
        child_credit = 0
        # The rate that a pregnancy earns, weighted by the months of each part.
        pregnancy_rate_months = 0
        months_running = 0
        for start, end, terms in parts:
            benefit = receives_best_start_foods_benefit(benunit, period, terms)
            last_young_parent_month = min_(
                max_(
                    birth + terms.young_parent_child_age_limit * MONTHS_IN_YEAR,
                    last_higher_rate_month,
                ),
                last_lower_rate_month,
            )
            last_month = where(
                benefit | no_public_funds,
                last_lower_rate_month,
                where(young_parent, last_young_parent_month, birth),
            )
            first_month = max_(birth, start)
            child_months = max_(min_(last_month, end) - first_month, 0)
            higher_rate_months = max_(
                min_(min_(last_month, last_higher_rate_month), end) - first_month, 0
            )
            child_credit = child_credit + terms.basic_rate * (
                child_months + higher_rate_months * (p.higher_rate_multiplier - 1)
            )
            pregnancy_rate_months = pregnancy_rate_months + (
                terms.basic_rate * (benefit | young_parent) * (end - start)
            )
            months_running += end - start
        weeks_in_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR
        pregnancy_weeks = clip(
            person("best_start_foods_pregnancy_paid_weeks", period),
            0,
            months_running * weeks_in_month,
        )
        credit = (
            child_credit * weeks_in_month
            + pregnancy_weeks * pregnancy_rate_months / months_running
        )
        if period.start.year == 2019:
            # Regulation 6(2): not for a week with a Healthy Start voucher. The
            # vouchers ended in Scotland on 31 March 2020.
            vouchers = benunit.sum(benunit.members("healthy_start_vouchers", period))
            credit = where(vouchers > 0, 0, credit)
        return scotland * credit

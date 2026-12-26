from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    awarded_between,
    awarded_in_each_period,
    received_in_each_period,
)

# Benefits that somebody's Universal Credit can open or end for some months.
BY_THE_MONTH = ("housing_benefit", "pension_credit", "income_support")


def receives_best_start_benefit_for_the_year(benunit, period):
    return (
        (benunit("claimant_or_partner_jsa_income", period) > 0)
        | (benunit("claimant_or_partner_esa_income", period) > 0)
        | (benunit("child_tax_credit", period) > 0)
        | (benunit("working_tax_credit", period) > 0)
    )


def can_apply_with_an_award(person, period, parameters, first_day, last_day):
    """Whether the family can apply for a grant that is open from ``first_day``
    to ``last_day`` (YYYYMMDD numbers, one for each person) while it qualifies.

    Universal Credit qualifies it on a day in an assessment period with an
    award or in the next one (SSI 2018/370 schedules 2 to 4, paragraph
    1(e)(ii) in schedule 2). Another benefit counts on its own days: the whole
    year, except where Universal Credit in the home opens or ends it for some
    months. The young parents' route counts for the whole year."""
    benunit = person.simulation.populations["benunit"]
    awarded = awarded_in_each_period(benunit, period, parameters)
    if awarded is None:
        return np.ones(person.count, dtype=bool)
    all_year = receives_best_start_benefit_for_the_year(benunit, period) | benunit(
        "best_start_qualifying_young_parent", period
    )
    others = received_in_each_period(benunit, period, parameters, BY_THE_MONTH)

    def open_with(periods, after):
        return awarded_between(
            [benunit.project(on) for on in periods],
            period.start.year,
            first_day,
            last_day,
            after,
        )

    # A benefit paid in every month counts before and after the year too.
    all_year |= np.logical_and.reduce(others)
    return benunit.project(all_year) | open_with(awarded, 1) | open_with(others, 0)


class best_start_qualifying_benefit(Variable):
    label = "Receives a qualifying benefit for Best Start Grant and Best Start Foods"
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/370/schedule/1",
        "https://www.legislation.gov.uk/ssi/2019/193/regulation/10",
    )

    def formula(benunit, period, parameters):
        received = receives_best_start_benefit_for_the_year(benunit, period)
        for name in ("universal_credit", *BY_THE_MONTH):
            received = received | (benunit(name, period) > 0)
        return received

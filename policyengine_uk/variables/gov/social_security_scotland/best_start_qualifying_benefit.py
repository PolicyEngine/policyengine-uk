from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    awarded_between,
    awarded_in_each_period,
    in_each_part_of_the_year,
)


def can_apply_with_an_award(person, period, parameters, first_day, last_day):
    """Whether the family can apply for a grant that is open from ``first_day``
    to ``last_day`` (YYYYMMDD numbers, one for each person) while it qualifies.

    Universal Credit qualifies it on a day in an assessment period with an
    award or in the next one (SSI 2018/370 schedules 2 to 4, paragraph
    1(e)(ii) in schedule 2). Another benefit counts for the whole year, except
    Housing Benefit in the months in which only Universal Credit opens it."""
    benunit = person.simulation.populations["benunit"]
    awarded = awarded_in_each_period(benunit, period, parameters)
    if awarded is None:
        return np.ones(person.count, dtype=bool)
    all_year = benunit("best_start_qualifying_young_parent", period) | ~(
        np.logical_or.reduce(awarded)
    )
    for name in QUALIFYING_BENEFITS:
        if name not in ("universal_credit", "housing_benefit"):
            all_year = all_year | (benunit(name, period) > 0)
    housing_benefit = benunit("housing_benefit", period) > 0
    in_scotland = benunit.household("country", period).decode_to_str() == "SCOTLAND"
    found = in_each_part_of_the_year(
        benunit,
        period,
        parameters,
        "housing_benefit",
        lambda: in_scotland & housing_benefit,
    )
    people, parts = found or (np.zeros(person.count, dtype=bool), [(0, 12, 0)])
    by_part = benunit.any(people)
    months = [
        where(by_part, values > 0, housing_benefit)
        for _, length, values in parts
        for _ in range(length)
    ]
    # A benefit paid in every month counts before and after the year too.
    all_year = benunit.project(all_year | np.logical_and.reduce(months))
    year = period.start.year

    def open_with(periods, after):
        periods = [benunit.project(on) for on in periods]
        return awarded_between(periods, year, first_day, last_day, after)

    return all_year | open_with(awarded, 1) | open_with(months, 0)


QUALIFYING_BENEFITS = (
    "universal_credit",
    "housing_benefit",
    "pension_credit",
    "income_support",
    "claimant_or_partner_jsa_income",
    "claimant_or_partner_esa_income",
    "child_tax_credit",
    "working_tax_credit",
)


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
        return np.logical_or.reduce(
            [benunit(name, period) > 0 for name in QUALIFYING_BENEFITS]
        )

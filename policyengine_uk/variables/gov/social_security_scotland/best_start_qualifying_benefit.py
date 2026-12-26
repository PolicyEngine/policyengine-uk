from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import (
    awarded_between,
    awarded_in_each_period,
)


def receives_best_start_benefit_besides_universal_credit(benunit, period):
    return (
        (benunit("housing_benefit", period) > 0)
        | (benunit("pension_credit", period) > 0)
        | (benunit("income_support", period) > 0)
        | (benunit("claimant_or_partner_jsa_income", period) > 0)
        | (benunit("claimant_or_partner_esa_income", period) > 0)
        | (benunit("child_tax_credit", period) > 0)
        | (benunit("working_tax_credit", period) > 0)
    )


def can_apply_with_an_award(person, period, parameters, first_day, last_day):
    """Whether the family can apply for a grant that is open from ``first_day``
    to ``last_day`` (YYYYMMDD numbers, one for each person) while it qualifies.

    Universal Credit qualifies it on a day in an assessment period with an
    award or in the next one (SSI 2018/370 schedules 2 to 4, paragraph
    1(e)(ii) in schedule 2). Another benefit, or the young parents' route,
    counts for the whole year."""
    benunit = person.simulation.populations["benunit"]
    awarded = awarded_in_each_period(benunit, period, parameters)
    if awarded is None:
        return np.ones(person.count, dtype=bool)
    other = receives_best_start_benefit_besides_universal_credit(
        benunit, period
    ) | benunit("best_start_qualifying_young_parent", period)
    return benunit.project(other) | awarded_between(
        [benunit.project(on) for on in awarded],
        period.start.year,
        first_day,
        last_day,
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
        return (
            benunit("universal_credit", period) > 0
        ) | receives_best_start_benefit_besides_universal_credit(benunit, period)

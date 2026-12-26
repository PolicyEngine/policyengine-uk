from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    is_reclaim_month,
    pence,
    taper_rate,
    tapered,
)


def _no_unearned_income_or_floor(benunit, period):
    return (benunit("uc_reclaim_unearned_income", period) == 0) & (
        benunit("uc_reclaim_minimum_income_floor", period) == 0
    )


class uc_first_reclaim_supported(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = MONTH
    label = "Can calculate this first consecutive Universal Credit reclaim"
    documentation = (
        "Only for first reclaims starting on the first of a month from April "
        "2021 through March 2027, except November and December 2021, when "
        "the taper changed. Supply explicit zero unearned income and no "
        "applicable minimum income floor in both months. uc_reclaim_stage "
        "declares the same single claimant in Great Britain and the other "
        "facts. The model doesn't compare that declaration with the "
        "household's annual region, relationship or claimant facts. "
        "Read one month at a time: a simulation refuses any other period. "
        "False means no decision for that month, "
        "even if an amount output reads zero."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01"

    def formula(benunit, period, parameters):
        if not is_reclaim_month(period):
            return benunit.filled_array(False)

        previous = period.offset(-1)
        # The stage declares the claimant and the place. Annual facts can't
        # settle either: Core fills another household's missing roles, region
        # or relationship with defaults in a mixed batch.
        stage = benunit("uc_reclaim_stage", period)
        stages = stage.possible_values
        ended = benunit("uc_reclaim_stage", previous) == stages.ENDED_ON_EARNINGS
        first = (stage == stages.FIRST_RECLAIM) | (stage == stages.EXEMPT_FIRST_RECLAIM)
        earnings = benunit("uc_reclaim_earnings", previous)
        allowance = benunit("uc_reclaim_work_allowance", previous)
        maximum = benunit("uc_reclaim_maximum_amount", previous)
        rate = taper_rate(benunit, previous, parameters)
        reduction = tapered(max_(pence(earnings) - pence(allowance), 0), rate)
        return (
            ended
            & first
            & _no_unearned_income_or_floor(benunit, previous)
            & _no_unearned_income_or_floor(benunit, period)
            & (earnings >= 0)
            & (allowance >= 0)
            & (maximum > 0)
            & (reduction >= pence(maximum))
            & (benunit("uc_reclaim_earnings", period) >= 0)
            & (benunit("uc_reclaim_work_allowance", period) >= 0)
            & (benunit("uc_reclaim_maximum_amount", period) > 0)
        )

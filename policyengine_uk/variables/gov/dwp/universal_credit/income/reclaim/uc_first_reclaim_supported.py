from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    pence,
    tapered,
)


class uc_first_reclaim_supported(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = MONTH
    label = "Can calculate this first consecutive Universal Credit reclaim"
    documentation = (
        "Only for first reclaims starting on the first of a month from April "
        "2022 through March 2023. See uc_reclaim_stage for required facts. "
        "False means no decision, even if an amount output reads zero."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01"

    def formula(benunit, period, parameters):
        # Coverage boundary, not the sunset of the temporary disregard.
        month = period.start.year, period.start.month
        if period.start.day != 1 or not (2022, 4) <= month < (2023, 4):
            return benunit.empty_array()

        previous = period.offset(-1)
        stage = benunit("uc_reclaim_stage", period)
        stages = stage.possible_values
        ended = benunit("uc_reclaim_stage", previous) == stages.ENDED_ON_EARNINGS
        first = (stage == stages.FIRST_RECLAIM) | (stage == stages.EXEMPT_FIRST_RECLAIM)
        earnings = benunit("uc_reclaim_earnings", previous)
        allowance = benunit("uc_reclaim_work_allowance", previous)
        maximum = benunit("uc_reclaim_maximum_amount", previous)
        rate = parameters(previous).gov.dwp.universal_credit.means_test.reduction_rate
        reduction = tapered(max_(pence(earnings) - pence(allowance), 0), rate)
        return (
            ended
            & first
            & (earnings >= 0)
            & (allowance >= 0)
            & (maximum > 0)
            & (reduction >= pence(maximum))
            & (benunit("uc_reclaim_earnings", period) >= 0)
            & (benunit("uc_reclaim_work_allowance", period) >= 0)
            & (benunit("uc_reclaim_maximum_amount", period) > 0)
        )

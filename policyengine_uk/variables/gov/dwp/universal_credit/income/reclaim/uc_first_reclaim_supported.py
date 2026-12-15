from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    is_reclaim_month,
    pence,
    tapered,
)


def _assessment_in_scope(benunit, period):
    year = period.this_year
    country = benunit.household("country", year)
    countries = country.possible_values
    gb_country = (
        (country == countries.ENGLAND)
        | (country == countries.SCOTLAND)
        | (country == countries.WALES)
    )
    # In a mixed batch Core can fill missing country and is_couple inputs
    # with England and False, bypassing the region and relation formulas.
    region = benunit.household("region", year)
    regions = region.possible_values
    relation = benunit("relation_type", year)
    return (
        gb_country
        & (region != regions.NORTHERN_IRELAND)
        & (region != regions.UNKNOWN)
        & ~benunit("is_couple", year)
        & (relation != relation.possible_values.COUPLE)
        & (benunit("uc_reclaim_unearned_income", period) == 0)
        & (benunit("uc_reclaim_minimum_income_floor", period) == 0)
    )


class uc_first_reclaim_supported(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = MONTH
    label = "Can calculate this first consecutive Universal Credit reclaim"
    documentation = (
        "Only for first reclaims starting on the first of a month from April "
        "2022 through March 2023. Both months must have the same single GB "
        "claimant, explicit zero unearned income and no applicable minimum "
        "income floor. See uc_reclaim_stage for the remaining facts. "
        "False means no decision, even if an amount output reads zero."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01"

    def formula(benunit, period, parameters):
        if not is_reclaim_month(period):
            return benunit.filled_array(False)

        previous = period.offset(-1)
        # Count the claimant and any partner, excluding dependants. Check
        # both years for a December termination and January reclaim.
        old_claimants = benunit.members("is_uc_claimant", previous.this_year)
        new_claimants = benunit.members("is_uc_claimant", period.this_year)
        same_single_claimant = (
            (benunit.sum(old_claimants) == 1)
            & (benunit.sum(new_claimants) == 1)
            & benunit.any(old_claimants & new_claimants)
        )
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
            & same_single_claimant
            & _assessment_in_scope(benunit, previous)
            & _assessment_in_scope(benunit, period)
            & (earnings >= 0)
            & (allowance >= 0)
            & (maximum > 0)
            & (reduction >= pence(maximum))
            & (benunit("uc_reclaim_earnings", period) >= 0)
            & (benunit("uc_reclaim_work_allowance", period) >= 0)
            & (benunit("uc_reclaim_maximum_amount", period) > 0)
        )

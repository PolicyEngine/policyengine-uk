import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import grace_period_share, guardian_share


class housing_benefit_benefit_cap_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit benefit cap reduction"
    documentation = (
        "The reduction the benefit cap makes to Housing Benefit: the excess "
        "of the welfare benefits of the claimant or couple over the Housing "
        "Benefit cap, limited so that the reduction never takes Housing "
        "Benefit below the minimum amount, 50 pence a week (HB Regs 2006 "
        "regs. 75 and 75D). The minimum is a whole year's, £26, even where "
        "Housing Benefit is payable for only part of the year. A smaller "
        "award is left as it is, neither reduced nor topped up. In Northern "
        "Ireland's first year the reduction covers only the share of the year "
        "after the cap started (benefit_cap_share_of_year_in_operation). The "
        "cap takes nothing in the weeks a grace period covers "
        "(housing_benefit_benefit_cap_grace_period_weeks, reg. 75E(3)) "
        "or in weeks of Guardian's Allowance entitlement (reg. 75F). "
        "After income-related ESA with support ends, the cap compares "
        "the other benefits, spread evenly over the year, with the limit. "
        "It runs in the benefit weeks after the one with the last day of "
        "that award: 39 in Great Britain and 26 in Northern Ireland in "
        "2026-27."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75E",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75F",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/5",
        "https://www.legislation.gov.uk/nisr/2016/55/made",
    )

    def formula(benunit, period, parameters):
        limit = benunit("housing_benefit_benefit_cap", period)
        return housing_benefit_reduction(benunit, period, parameters, limit)


def weeks_with_ending_esa(benunit, period):
    """The share of the year's benefit weeks with income-related ESA with
    support that ends during the year, or 0 (reg 75F(1)(a))."""
    share = benunit("housing_benefit_esa_support_share", period)
    # A benefit week with any day of receipt is exempt. The share counts days
    # of a year of 365.
    weeks = np.ceil(np.round(share * 365 / 7, 3))
    return where((share > 0) & (share < 1), min_(weeks / WEEKS_IN_YEAR, 1), 0)


def housing_benefit_reduction(benunit, period, parameters, limit):
    """Apply the minimum award and exempt weeks to the annual excess."""
    ending_esa = weeks_with_ending_esa(benunit, period)
    # The income-related award is wholly in its own weeks, so none of it
    # counts in the remainder.
    expired = where(
        ending_esa > 0, benunit("claimant_or_partner_esa_income", period), 0
    )
    excess = max_(benunit("benefit_cap_welfare_benefits", period) - expired - limit, 0)
    # Without the award, reg 5 takes a couple with a member over the
    # qualifying age to the pension-age regulations, which have no cap.
    person = benunit.members
    over_qualifying_age = benunit.any(
        person("is_claimant_or_partner", period)
        & person("has_attained_state_pension_credit_qualifying_age", period)
    )
    leaves_cap = (
        (ending_esa > 0) & over_qualifying_age & ~benunit("is_uc_entitled", period)
    )
    entitlement = benunit("housing_benefit_pre_benefit_cap", period)
    minimum = (
        parameters(period).gov.dwp.housing_benefit.minimum_weekly_amount * WEEKS_IN_YEAR
    )
    reduction = min_(excess, max_(entitlement - minimum, 0))
    # The claimant and the partner can each have a 39-week period, so
    # only the length of the year limits the weeks.
    grace_period = grace_period_share(
        benunit,
        period,
        "housing_benefit_benefit_cap_grace_period_weeks",
        WEEKS_IN_YEAR,
    )
    # All are shares of the whole year, and the weeks entered are weeks
    # in which the cap would otherwise run, so they come off its share.
    in_operation = benunit("benefit_cap_share_of_year_in_operation", period)
    # Reg 75F can overlap reg 75E. The entry for grace weeks leaves out the
    # weeks with ESA, so those two add up. Guardian's Allowance has no dates:
    # assume the shorter period falls inside the longer. Full years already
    # lift the cap.
    guardian = guardian_share(benunit, period, parameters, uc=False)
    exempt = max_(ending_esa + grace_period, where(guardian < 1, guardian, 0))
    return where(leaves_cap, 0, reduction * max_(in_operation - exempt, 0))

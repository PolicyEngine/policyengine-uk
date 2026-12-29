import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import grace_period_share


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
        "(housing_benefit_benefit_cap_grace_period_weeks, reg. 75E(3)). "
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
        # Reg 75F(1)(a) covers only weeks of receipt. The income-related
        # award is wholly in those weeks, so none counts in the remainder.
        share = benunit("housing_benefit_esa_support_share", period)
        ends_within_year = (share > 0) & (share < 1)
        # A benefit week with any day of receipt is exempt.
        # The share counts days of a year of 365.
        weeks = np.ceil(np.round(share * 365 / 7, 3))
        partial = where(ends_within_year, min_(weeks / WEEKS_IN_YEAR, 1), 0)
        # Without the award, reg 5 takes a couple with a member over the
        # qualifying age to the pension-age regulations, which have no cap.
        person = benunit.members
        over_qualifying_age = benunit.any(
            person("is_claimant_or_partner", period)
            & person("has_attained_state_pension_credit_qualifying_age", period)
        )
        leaves_cap = (
            ends_within_year & over_qualifying_age & ~benunit("is_uc_entitled", period)
        )
        expired = where(
            partial > 0, benunit("claimant_or_partner_esa_income", period), 0
        )
        excess = max_(
            benunit("benefit_cap_welfare_benefits", period)
            - expired
            - benunit("housing_benefit_benefit_cap", period),
            0,
        )
        entitlement = benunit("housing_benefit_pre_benefit_cap", period)
        minimum = (
            parameters(period).gov.dwp.housing_benefit.minimum_weekly_amount
            * WEEKS_IN_YEAR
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
        capped = max_(in_operation - partial - grace_period, 0)
        return where(leaves_cap, 0, reduction * capped)

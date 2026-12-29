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
        "or in weeks of Guardian's Allowance entitlement (reg. 75F)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75E",
        "https://www.legislation.gov.uk/nisr/2016/55/made",
    )

    def formula(benunit, period, parameters):
        limit = benunit("housing_benefit_benefit_cap", period)
        return housing_benefit_reduction(benunit, period, parameters, limit)


def housing_benefit_reduction(benunit, period, parameters, limit):
    """Apply the minimum award and exempt weeks to the annual excess."""
    excess = max_(benunit("benefit_cap_welfare_benefits", period) - limit, 0)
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
    # Both are shares of the whole year, and the weeks entered are weeks
    # in which the cap would otherwise run, so they come off its share.
    in_operation = benunit("benefit_cap_share_of_year_in_operation", period)
    # Reg 75F can overlap reg 75E. Without dates assume the shorter
    # period falls inside the longer. Full years already lift the cap.
    guardian = guardian_share(benunit, period, parameters, uc=False)
    exempt = max_(grace_period, where(guardian < 1, guardian, 0))
    return reduction * max_(in_operation - exempt, 0)

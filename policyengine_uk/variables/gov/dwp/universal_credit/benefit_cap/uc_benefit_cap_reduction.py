from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import period_total, september_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    awards_by_period,
    benefit_cap_reductions_by_period,
)


class uc_benefit_cap_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit benefit cap reduction"
    documentation = (
        "The reduction the benefit cap makes to a Universal Credit award: the "
        "excess of the welfare benefits of the single person or couple over "
        "the Universal Credit cap, minus the childcare costs element, and "
        "nothing where the childcare costs element is greater than the "
        "excess (UC Regs 2013 reg. 81). Housing Benefit counts as nil in the "
        "welfare benefits (reg. 80(2A)). The cap reduces an award of Universal "
        "Credit (reg. 78(1)), so there is no reduction without one. This is the "
        "amount reg. 81 takes off, which can exceed the award before the cap; "
        "the award goes no lower than nil, so the amount actually removed, "
        "uc_benefit_cap_reduction_after_floor, is the smaller of the two "
        "under current law. A binding protected floor can lower that amount "
        "further. That applied amount is the Universal Credit part of "
        "benefit_cap_reduction. It is multiplied by the share of the year the "
        "cap is in operation where the family lives "
        "(benefit_cap_share_of_year_in_operation). Where a grace period "
        "covers part of the year (reg. 82(1)(b), "
        "uc_benefit_cap_grace_period_months), this still includes the months "
        "the period covers, and the applied amount leaves them out. For a "
        "family with student income, which counts in some assessment periods "
        "only, it is the sum of the reductions in each period."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/78",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/79",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/80",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/81",
    )

    def formula(benunit, period, parameters):
        split = september_amount(benunit, period, "uc_benefit_cap_reduction")
        if split is not None:
            return split
        # Reg 80(2A): where the welfare benefit is Housing Benefit, "the
        # amount to be used is nil". benefit_cap_welfare_benefits counts it
        # for the Housing Benefit cap (HB Regs 2006 reg 75C(2)(b));
        # uc_benefit_cap_welfare_benefits leaves it out, so Universal Credit
        # caps a family paid both on its other benefits.
        welfare_benefits = benunit("uc_benefit_cap_welfare_benefits", period)
        excess = max_(welfare_benefits - benunit("uc_benefit_cap", period), 0)
        reduction = max_(excess - benunit("uc_childcare_element", period), 0)
        award = benunit("universal_credit_pre_benefit_cap", period)
        share = benunit("benefit_cap_share_of_year_in_operation", period)
        # In a part year the cap can take at most that share of the award, so
        # limit the reduction to the award before taking the share.
        part_year = min_(reduction, award) * share
        reduction = where(award > 0, where(share < 1, part_year, reduction), 0)
        by_period = awards_by_period(benunit, period, parameters)
        if by_period is None:
            return reduction
        # A supplied total of welfare benefits stands for the year. It does not
        # say what the family was entitled to in each period.
        if (
            is_supplied_input(
                benunit, "uc_benefit_cap_welfare_benefits", period, welfare_benefits
            )
            or supplied_input(benunit, "benefit_cap_welfare_benefits", period)
            is not None
        ):
            return reduction
        # Student income lowers the award in some assessment periods only, and
        # reg 81 applies the cap in each.
        known, awards = by_period
        capped = benefit_cap_reductions_by_period(benunit, period, awards)
        return where(known, period_total(benunit, period, capped), reduction)

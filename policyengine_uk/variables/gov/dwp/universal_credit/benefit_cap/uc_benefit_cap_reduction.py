from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_award_periods import split_year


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
        "(benefit_cap_share_of_year_in_operation). In 2021-22, when the award "
        "changed between assessment periods, the cap applies to each of them."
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
        # Reg 80(2A): where the welfare benefit is Housing Benefit, "the
        # amount to be used is nil". benefit_cap_welfare_benefits counts it
        # for the Housing Benefit cap (HB Regs 2006 reg 75C(2)(b));
        # uc_benefit_cap_welfare_benefits leaves it out, so Universal Credit
        # caps a family paid both on its other benefits.
        # Asked before the other benefits, which lead to the same question through
        # a long chain of calls. Python limits how deep calls can go.
        whole_year = benunit("uc_counts_the_whole_year", period)
        welfare_benefits = benunit("uc_benefit_cap_welfare_benefits", period)
        cap = benunit("uc_benefit_cap", period)
        childcare = benunit("uc_childcare_element", period)
        award = benunit("universal_credit_pre_benefit_cap", period)

        def reduction_from(welfare_benefits):
            return max_(max_(welfare_benefits - cap, 0) - childcare, 0)

        reduction = reduction_from(welfare_benefits)
        periods = split_year(benunit, period, parameters)
        if periods is not None:
            # The cap applies to each assessment period (reg. 79(2)), so test
            # each one's award as if it lasted all year.
            in_the_year = sum(amount for _, amount in periods)
            reductions = [
                (amount > 0)
                * reduction_from(
                    welfare_benefits + (amount * MONTHS_IN_YEAR - in_the_year) / 100
                )
                for _, amount in periods
            ]
            by_period = sum(reductions) / MONTHS_IN_YEAR
            reduction = where(whole_year, reduction, by_period)
        share = benunit("benefit_cap_share_of_year_in_operation", period)
        # In a part year the cap can take at most that share of the award, so
        # limit the reduction to the award before taking the share.
        part_year = min_(reduction, award) * share
        return where(award > 0, where(share < 1, part_year, reduction), 0)

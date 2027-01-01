from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.legacy_benefits_closed import (
    can_hold_own_tax_credits,
)


class cost_of_living_means_tested_payment(Variable):
    label = "Means-tested cost-of-living payment"
    documentation = (
        "The means-tested Cost of Living Payments to the benefit unit in the "
        "year. Under the Social Security (Additional Payments) Acts 2022 and "
        "2023 a person means an individual or a couple, so each benefit unit "
        "qualifies on its own. The Secretary of State pays a benefit unit "
        "with a qualifying benefit, and HMRC pays one with a qualifying tax "
        "credit and no qualifying benefit. In 2022-23 HMRC pays a benefit "
        "unit on tax credits alone only where its yearly award of either "
        "credit reaches minimum_tax_credit_award. Tax credits reported for a "
        "pupil in their own right count too, and a benefit unit gets one "
        "payment. The model tests awards over "
        "the year. The first 2023-24 payment (decided_before_year) goes by an "
        "award in February 2023 instead where "
        "cost_of_living_payment_february_2023_award is entered."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2022/38/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/38/section/2",
        "https://www.legislation.gov.uk/ukpga/2022/38/section/4",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/1",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/3",
        "https://www.legislation.gov.uk/uksi/2023/361/made",
    ]

    def formula(benunit, period, parameters):
        p = parameters(
            period
        ).gov.treasury.cost_of_living_support.means_tested_households
        on_benefit = add(benunit, period, p.qualifying_benefits) > 0
        # The formula tests each credit's own award against the minimum,
        # following "the credit in question" in section 2(2) of the 2022 Act,
        # not the credits' sum.
        # The family's credits leave out a pupil's own award, and the report
        # is all the model knows of it.
        on_tax_credit = False
        own = can_hold_own_tax_credits(benunit.members, period)
        for credit in p.qualifying_tax_credits:
            award = benunit(credit, period)
            own_award = benunit.max(own * benunit.members(f"{credit}_reported", period))
            for amount in (award, own_award):
                on_tax_credit = on_tax_credit | (
                    (amount > 0) & (amount >= p.minimum_tax_credit_award)
                )
        qualifies = on_benefit | on_tax_credit
        # The first 2023-24 payment goes by an award in February 2023. Without
        # an entry the award for the year stands for that one too.
        february_award = benunit("cost_of_living_payment_february_2023_award", period)
        states = february_award.possible_values
        qualified_before_year = (february_award == states.HAD_AWARD) | (
            qualifies & (february_award != states.HAD_NO_AWARD)
        )
        # A reform can set the year's total below the part decided before it.
        decided_before_year = min_(p.decided_before_year, p.amount)
        return (
            decided_before_year * qualified_before_year
            + (p.amount - decided_before_year) * qualifies
        )

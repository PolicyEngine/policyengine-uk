from policyengine_uk.model_api import *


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
        "credit reaches minimum_tax_credit_award."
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
    ]

    def formula(benunit, period, parameters):
        p = parameters(
            period
        ).gov.treasury.cost_of_living_support.means_tested_households
        on_benefit = add(benunit, period, p.qualifying_benefits) > 0
        # The formula tests each credit's own award against the minimum,
        # following "the credit in question" in section 2(2) of the 2022 Act,
        # not the credits' sum.
        on_tax_credit = False
        for credit in p.qualifying_tax_credits:
            award = benunit(credit, period)
            on_tax_credit = on_tax_credit | (
                (award > 0) & (award >= p.minimum_tax_credit_award)
            )
        qualifies = on_benefit | on_tax_credit
        total = p.amount * qualifies
        first_payment = min_(p.first_payment, p.amount)
        if not first_payment:
            return total

        # The UC assessment period ending in the month to 25 February
        # precedes expiry. Use the prior annual award as a steady-claim
        # proxy for those units. Keep the single-year estimate elsewhere.
        previous = period.offset(-1)
        expired = benunit.filled_array(False)
        for name in (
            "uc_is_in_startup_period",
            "uc_is_adopter_in_first_year",
            "uc_is_responsible_foster_parent_of_child_under_one",
            "uc_is_in_pregnancy_or_post_confinement_period",
            "tax_free_childcare_self_employment_start_up_period",
            "tax_free_childcare_qualifying_temporary_absence",
        ):
            expired |= benunit.any(
                benunit.members(name, previous) & ~benunit.members(name, period)
            )
        if not expired.any():
            return total

        prior_award = add(benunit, previous, p.qualifying_benefits) > 0
        for credit in p.qualifying_tax_credits:
            prior_award |= benunit(credit, previous) > 0
        split = first_payment * prior_award + (p.amount - first_payment) * qualifies
        return where(expired, split, total)

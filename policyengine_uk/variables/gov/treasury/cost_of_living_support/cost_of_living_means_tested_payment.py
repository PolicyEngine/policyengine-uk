from policyengine_uk.model_api import *


class cost_of_living_means_tested_payment(Variable):
    label = "Means-tested cost-of-living payment"
    documentation = (
        "The means-tested Cost of Living Payments to the benefit unit in the "
        "year. Under the Social Security (Additional Payments) Acts 2022 and "
        "2023 each eligible individual or couple gets one payment for each "
        "qualifying day. The annual model uses the total for all qualifying days "
        "and adds the claimant or couple’s payment and any separate "
        "payments for other members of the benefit unit. The Secretary of "
        "State pays people on qualifying benefits, including a positive "
        "Universal Credit award withheld for debt recovery. HMRC pays people "
        "on qualifying tax credits alone. In 2022-23 HMRC pays only where "
        "the yearly award of either "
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
        "https://www.legislation.gov.uk/ukpga/2023/7/section/2",
        "https://www.gov.uk/guidance/cost-of-living-payment",
        "https://www.legislation.gov.uk/ukpga/2023/7/section/3",
    ]

    def formula(benunit, period, parameters):
        p = parameters(
            period
        ).gov.treasury.cost_of_living_support.means_tested_households
        if p.amount == 0:
            return benunit.empty_array()

        person = benunit.members
        in_family_claim = person("is_claimant_or_partner", period)
        on_benefit = add(person, period, p.qualifying_benefits) > 0
        # The benefit cap reduces the award. Debt recovery reduces the payment.
        uc_before_cap = benunit("universal_credit_pre_benefit_cap", period)
        uc_cap = benunit("uc_benefit_cap_reduction_after_floor", period)
        uc_debt_recovery = benunit("uc_deductions", period)
        positive_award_with_recovery = (
            benunit("claims_universal_credit", period)
            & (uc_before_cap > uc_cap)
            & (uc_debt_recovery > 0)
        )
        family_on_benefit = (
            benunit.any(in_family_claim & on_benefit) | positive_award_with_recovery
        )
        # The formula tests each credit's own award against the minimum,
        # following "the credit in question" in section 2(2) of the 2022 Act,
        # not the credits' sum.
        family_on_tax_credit = False
        other_on_tax_credit = False
        for credit in p.qualifying_tax_credits:
            award = benunit(credit, period)
            family_on_tax_credit = family_on_tax_credit | (
                (award > 0) & (award >= p.minimum_tax_credit_award)
            )
            if credit in ("child_tax_credit", "working_tax_credit"):
                reported_award = person(f"{credit}_reported", period)
                other_on_tax_credit = other_on_tax_credit | (
                    (reported_award > 0)
                    & (reported_award >= p.minimum_tax_credit_award)
                )
        family_payment = family_on_benefit | family_on_tax_credit
        tax_credits_active = parameters(period).gov.dwp.tax_credits.active
        other_payees = benunit.sum(
            ~in_family_claim & (on_benefit | (tax_credits_active & other_on_tax_credit))
        )
        return p.amount * (family_payment + other_payees)

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.bereavement_support_payment.bsp_calculated_initial_payment import (
    bsp_initial_payment_in_award,
)


class oxford_council_tax_reduction_universal_credit_other_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Oxford Council Tax Reduction other income of a Universal Credit applicant"
    documentation = (
        "The yearly other (unearned) income that Oxford City Council adds to "
        "DWP's net earned income and the Universal Credit awarded for a "
        "working-age applicant who receives Universal Credit (Appendix 3). The "
        "council lists the income it ignores in Appendix 3 and takes all other "
        "unearned income into account. It applies its Appendix 5 disregards, "
        "Child Benefit and child maintenance among them, only to applicants "
        "without Universal Credit. The model lists the sources, with the "
        "reason for each, in "
        "gov.local_authorities.oxford.council_tax_reduction.universal_credit."
        "other_income_sources. It counts Child Benefit, child maintenance, the "
        "receipts DWP counts as Universal Credit unearned income, the Scottish "
        "Carer Supplement and the other receipts the council does not ignore. "
        "It leaves out Universal Credit's assumed yield from capital "
        "(uc_tariff_income) and income derived from capital, which the "
        "council treats as capital (Part 1 para 30 and Annex 7). It also "
        "leaves out the miscellaneous income that the model already counts in "
        "DWP's net earned income (uc_individual_earned_income_before_mif) and "
        "counts the rest (uc_unearned_miscellaneous_income). It takes off the "
        "part of bsp it knows is the first month's "
        "Bereavement Support Payment. The council lists that payment as "
        "capital it ignores for 52 weeks (Appendix 6), and the model takes "
        "it that it is not income either. It takes off £46.40 a week of "
        "each Carer's Allowance award in 2025-26, when the council ignores "
        "that much "
        "(carers_allowance_disregard). The model counts the "
        "applicant's and partner's income, as in "
        "council_tax_reduction_applicable_income: a household head who applies "
        "alone counts only their own, and the benefit unit's awards belong to "
        "its claimant and partner. The model counts student loans and "
        "grants under Annex 8, with the council's own disregards "
        "(oxford_council_tax_reduction_student_income)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26/3",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26/4",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
    )

    def formula(benunit, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.oxford.council_tax_reduction.universal_credit
        # Oxford City Council bases the income on "the income of the
        # applicant and, where appropriate, their partner" (Appendix 3), so
        # the model counts a person's receipts for the applicant and partner
        # only. The benefit unit's awards (Child Benefit and the rest) belong
        # to its claimant and partner, so the model leaves them out where the
        # household head applies alone.
        person = benunit.members
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        applicant_family = ~benunit("council_tax_reduction_head_applies_alone", period)
        income = 0
        for source in p.other_income_sources:
            if person.entity.get_variable(source).entity.is_person:
                amount = person(source, period)
                if source == "bsp":
                    # Appendix 6 lists the first month's payment as capital
                    # and ignores it for 52 weeks from receipt. We read that as
                    # meaning it is not income.
                    amount = amount - bsp_initial_payment_in_award(person, period)
                if source == "carers_allowance":
                    # The 2025-26 Appendix 3 ignores £46.40 a week of Carer's
                    # Allowance. It does not name Carer Support Payment.
                    amount = max_(
                        0, amount - p.carers_allowance_disregard * WEEKS_IN_YEAR
                    )
                income = income + benunit.sum(amount * applicant_or_partner)
            else:
                income = income + benunit(source, period) * applicant_family
        return income

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp._bsp_award import bsp_award, has_bsp_claim
from policyengine_uk.variables.gov.dwp.bsp import bsp
from policyengine_uk.variables.gov.dwp.bsp_instalments import bsp_instalments


class oxford_council_tax_reduction_universal_credit_other_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Oxford Council Tax Reduction other income of a Universal Credit applicant"
    documentation = (
        "The annual equivalent of the weekly other (unearned) income that "
        "Oxford City Council adds to DWP's net earned income and the Universal "
        "Credit awarded for a "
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
        "For a calculated Bereavement Support Payment claim, it counts the "
        "regular instalment rate on the assessment date and excludes the initial "
        "payment. It treats undifferentiated reports and direct award overrides "
        "as regular income. "
        "It leaves out Universal Credit's assumed yield from capital "
        "(uc_tariff_income) and income derived from capital, which the "
        "council treats as capital (Part 1 para 30 and Annex 7). It also "
        "leaves out miscellaneous income, which the model already counts in "
        "DWP's net earned income (uc_individual_earned_income_before_mif; "
        "#1961). The model counts the "
        "applicant's and partner's income, as in "
        "council_tax_reduction_applicable_income: a household head who applies "
        "alone counts only their own, and the benefit unit's awards belong to "
        "its claimant and partner. The model does not count student loans or "
        "grants, which the council counts under Annex 8 with its own "
        "disregards."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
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
                if source == "bsp" and not replaces_definition(person, bsp, period):
                    if replaces_definition(person, bsp_instalments, period):
                        instalment_income = person("bsp_instalments", period)
                    else:
                        assessment_date = person.benunit(
                            "oxford_council_tax_reduction_assessment_date", period
                        )
                        _, _, monthly_rate = bsp_award(
                            person, period, parameters, assessment_date=assessment_date
                        )
                        instalment_income = monthly_rate * MONTHS_IN_YEAR
                    receipt = where(
                        has_bsp_claim(person, period),
                        instalment_income,
                        person("bsp_reported", period),
                    )
                else:
                    receipt = person(source, period)
                income = income + benunit.sum(receipt * applicant_or_partner)
            else:
                income = income + benunit(source, period) * applicant_family
        return income

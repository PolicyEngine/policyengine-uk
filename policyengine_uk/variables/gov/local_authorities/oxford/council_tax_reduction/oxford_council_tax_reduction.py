from policyengine_uk.model_api import *
import numpy as np
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_working_age,
)


class oxford_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Oxford Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26/3",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26/4",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/4",
    )

    def formula(benunit, period, parameters):
        ctr = parameters(period).gov.local_authorities.oxford.council_tax_reduction
        household = benunit.household
        working_age = is_oxford_working_age(
            household("local_authority", period),
            household("country", period),
            benunit("council_tax_reduction_pensioner", period),
        )
        is_household_head_benunit = benunit(
            "council_tax_reduction_claimant_benunit", period
        )
        would_claim = benunit("would_claim_council_tax_reduction", period)
        # Appendix 3 covers applicants awarded Universal Credit, or who would
        # be but for deductions or other adjustments to the award.
        has_uc_award = applicant_has_universal_credit(benunit, period)

        relevant_income_based_benefit = benunit(
            "council_tax_reduction_relevant_income_based_benefit",
            period,
        )
        # Scheme paragraphs 28-29 apply the limit to capital not ignored by
        # Appendix 6, which ignores capital already taken into account for
        # Universal Credit, Income Support, income-based Jobseeker's Allowance
        # or income-related Employment and Support Allowance.
        capital = where(
            has_uc_award | relevant_income_based_benefit,
            0,
            benunit("council_tax_reduction_assessable_capital", period),
        )
        capital_eligible = capital <= ctr.means_test.capital_limit
        weekly_tariff_income = np.ceil(
            max_(0, capital - ctr.means_test.tariff_income_threshold)
            / ctr.means_test.tariff_income_step
        )

        # Applicable income leaves out Child Benefit, as Appendix 5 requires.
        # Paragraph 26 of the 2025-26 scheme also counts the Universal Credit
        # that an applicant could claim but has not claimed. The model does
        # not, so it can give such an applicant too high a reduction. The
        # 2026-27 paragraph 26 does not name Universal Credit.
        annual_income = benunit("council_tax_reduction_applicable_income", period)
        # Annex 8 counts the applicant's and partner's student loans and
        # grants, with or without Universal Credit. Applicable income does not
        # include them. The Appendix 3 income below has its own entry for them
        # (universal_credit.other_income_sources).
        person = benunit.members
        annual_income = annual_income + benunit.sum(
            person("oxford_council_tax_reduction_student_income", period)
            * person("is_council_tax_reduction_applicant_or_partner", period)
        )
        weekly_income = annual_income / WEEKS_IN_YEAR
        weekly_income += where(has_uc_award, 0, weekly_tariff_income)
        # Oxford City Council assesses an applicant without Universal Credit
        # under paragraphs 14 to 27, and one with it under Appendix 3, on
        # DWP's net earned income, the award and other income (scheme para.
        # 9). universal_credit.in_effect turns Appendix 3 on from April 2025,
        # when the first scheme the model holds starts. Before then an
        # applicant with an award keeps the income above, without Oxford's
        # tariff income.
        appendix_3 = has_uc_award & ctr.universal_credit.in_effect
        uc_weekly_income = (
            benunit("oxford_council_tax_reduction_universal_credit_income", period)
            / WEEKS_IN_YEAR
        )
        weekly_income = where(appendix_3, uc_weekly_income, weekly_income)
        weekly_income = where(
            relevant_income_based_benefit & ~has_uc_award, 0, weekly_income
        )

        support_rate = ctr.income_band.maximum_support_rate.calc(weekly_income)
        liability = household(
            "council_tax_reduction_maximum_eligible_liability", period
        ) * benunit("council_tax_reduction_joint_liability_share", period)
        non_dep_deductions = benunit(
            "oxford_council_tax_reduction_non_dep_deductions", period
        )
        award = max_(0, liability * support_rate - non_dep_deductions)
        return (
            working_age
            * is_household_head_benunit
            * would_claim
            * capital_eligible
            * award
        )

from policyengine_uk.model_api import *
import numpy as np
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    applicant_has_universal_credit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_working_age,
)
from policyengine_uk.variables.gov.local_authorities.oxford.council_tax_reduction.oxford_council_tax_reduction_student_income import (
    oxford_student_weekly_income,
)


class oxford_council_tax_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Oxford Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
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

        annual_income = benunit("council_tax_reduction_applicable_income", period)
        # Applicable income counts Child Benefit only where the applicant is
        # the benefit unit's claimant, so only then is it taken off again.
        child_benefit = benunit("child_benefit", period) * ~benunit(
            "council_tax_reduction_head_applies_alone", period
        )
        weekly_income = max_(0, annual_income - child_benefit) / WEEKS_IN_YEAR
        weekly_income += where(has_uc_award, 0, weekly_tariff_income)
        # Oxford City Council assesses an applicant without Universal Credit
        # under paragraphs 14 to 27, and one with it under Appendix 3, on
        # DWP's net earned income, the award and other income (scheme para.
        # 9). The model holds the 2026-27 scheme, and universal_credit.
        # in_effect turns Appendix 3 on from April 2026. Before then an
        # applicant with an award keeps the income above, without Oxford's
        # tariff income.
        appendix_3 = has_uc_award & ctr.universal_credit.in_effect
        uc_income = benunit(
            "oxford_council_tax_reduction_universal_credit_income", period
        )
        weekly_income = where(appendix_3, uc_income / WEEKS_IN_YEAR, weekly_income)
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
        if ctr.universal_credit.in_effect:
            weekly_award = appendix_3_award_by_week(
                benunit,
                period,
                parameters,
                ctr,
                uc_income,
                liability,
                non_dep_deductions,
                award,
            )
            award = where(appendix_3, weekly_award, award)
        return (
            working_age
            * is_household_head_benunit
            * would_claim
            * capital_eligible
            * award
        )


def appendix_3_award_by_week(
    benunit, period, parameters, ctr, annual_income, liability, deductions, annual_award
):
    """Band each week's assessed student income and sum the weekly reductions."""
    person = benunit.members
    applicant = person("is_council_tax_reduction_applicant_or_partner", period)
    annual_student_income = benunit.sum(
        person("oxford_council_tax_reduction_student_income", period) * applicant
    )
    other_weekly_income = (annual_income - annual_student_income) / WEEKS_IN_YEAR
    loan, grant, loan_first, loan_weeks, grant_first, grant_weeks = (
        oxford_student_weekly_income(person, period, parameters)
    )
    weekly_liability = liability / WEEKS_IN_YEAR
    weekly_deductions = deductions / WEEKS_IN_YEAR
    award = 0.0
    for week in range(1, WEEKS_IN_YEAR + 1):
        loan_paid = (week >= loan_first) & (week < loan_first + loan_weeks)
        grant_paid = (week >= grant_first) & (week < grant_first + grant_weeks)
        student_income = benunit.sum(
            applicant * (loan * loan_paid + grant * grant_paid)
        )
        weekly_income = max_(0, other_weekly_income + student_income)
        support_rate = ctr.income_band.maximum_support_rate.calc(weekly_income)
        award = award + max_(0, weekly_liability * support_rate - weekly_deductions)

    return where(annual_student_income > 0, award, annual_award)

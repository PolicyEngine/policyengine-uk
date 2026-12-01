from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.highest_education import (
    EducationType,
)


def in_other_non_liable_family(person, period):
    """Whether each person is outside every family claiming Council Tax
    Reduction for the household, outside every family liable for a share of
    its rent, and not paying the householder for their own occupation: all
    such people aged 18 or over are the applicants' non-dependants (SI
    2012/2885 reg 9(2)(a), (d)-(e) and the Welsh and Scottish equivalents).
    The eligibility for a non-dependant deduction and the local schemes'
    aggregation both use this, so they stay on one definition."""
    return (
        ~person.benunit("council_tax_reduction_claimant_benunit", period)
        & ~person.benunit("liable_for_share_of_household_rent", period)
        & ~person("pays_rent_to_householder", period)
    )


def is_full_time_student_non_dep(person, period):
    return (person("current_education", period) != EducationType.NOT_IN_EDUCATION) | (
        person("in_HE", period)
    )


def applicant_has_universal_credit(benunit, period):
    """Whether the Council Tax Reduction applicant has the benefit unit's
    Universal Credit award (council_tax_reduction_universal_credit_award),
    including one the benefit cap or deductions reduce to nil. The award
    belongs to the benefit unit's claimant and partner, so not to a household
    head who applies alone."""
    return benunit("council_tax_reduction_universal_credit_award", period)


def legacy_council_tax_reduction(
    benunit,
    period,
    ctr,
    working_age,
    non_dep_deductions_variable,
    additional_applicable_income=0,
    disregards_uc_capital=False,
):
    is_household_head_benunit = benunit(
        "council_tax_reduction_claimant_benunit", period
    )
    would_claim = benunit("would_claim_council_tax_reduction", period)
    applicable_amount = benunit("council_tax_reduction_applicable_amount", period)
    applicable_income = benunit("council_tax_reduction_applicable_income", period)
    has_uc_award = applicant_has_universal_credit(benunit, period)
    uc_applicable_amount = benunit("uc_maximum_amount", period)
    # The councils use "the calculation or estimate of the amount of the
    # income of the applicant ... made by the Secretary of State for the
    # purpose of determining the award of universal credit", plus "the amount
    # of the award of universal credit" (Council Tax Reduction Schemes
    # (Default Scheme) (England) Regulations 2012, Sch. para. 37(1) and
    # (3)(a)). Kingston upon Thames and Merton reproduce para. 37, Newham
    # refers to the same calculation and counts "the amount of entitlement to
    # universal credit", and Westminster bases its scheme on the Default
    # Scheme. The model takes that income as earned income after tax,
    # National Insurance and pension contributions, plus unearned income. The
    # Secretary of State applies the work allowance and taper to the award
    # (UC Regs 2013 reg. 22), not to the income, so the model counts earned
    # income before the work allowance. The Secretary of State reduces the
    # award for the benefit cap (reg. 81(1)), then recovers debts from it:
    # payments on account such as advances (SI 2013/383 reg. 10),
    # overpayments (SI 2013/384 reg. 10) and the claimant's liabilities to
    # third parties (SI 2013/380 Sch. 6 para. 2(1)). The Secretary of State
    # may not make a third-party deduction that leaves less than a penny
    # payable (Sch. 6 para. 3(1)(a)), and in para. 11(5) treats the award and
    # the amount payable as two figures. The councils count the award after
    # the benefit cap and before debt deductions.
    # universal_credit gives the amount payable, so the model adds
    # uc_deductions to it to recover that award.
    uc_award = benunit("universal_credit", period) + benunit("uc_deductions", period)
    uc_applicable_income = (
        benunit("uc_earned_income_before_work_allowance", period)
        + benunit("uc_unearned_income", period)
        + uc_award
    )
    applicable_amount = where(has_uc_award, uc_applicable_amount, applicable_amount)
    applicable_income = where(has_uc_award, uc_applicable_income, applicable_income)
    applicable_income += additional_applicable_income
    relevant_income_based_benefit = benunit(
        "council_tax_reduction_relevant_income_based_benefit",
        period,
    )
    liability = benunit.household(
        "council_tax_reduction_maximum_eligible_liability", period
    ) * benunit("council_tax_reduction_joint_liability_share", period)
    non_dep_deductions = benunit(non_dep_deductions_variable, period)
    excess_income = max_(0, applicable_income - applicable_amount)
    excess_income = where(
        relevant_income_based_benefit & ~has_uc_award, 0, excess_income
    )
    preliminary_award = max_(
        0,
        liability * ctr.maximum_support_rate
        - excess_income * ctr.means_test.withdrawal_rate
        - non_dep_deductions,
    )
    # council_tax_reduction_assessable_capital takes the Universal Credit
    # assessment for an award of Universal Credit (the default scheme's
    # para 37(6)), including one the benefit cap or deductions reduce to nil.
    # Most councils keep the default scheme's disregard of the whole capital of
    # an applicant on Income Support, income-based JSA or income-related ESA
    # (its Schedule 10 para 8); each scheme says whether it does.
    passported_capital_disregarded = (
        relevant_income_based_benefit
        & ctr.means_test.disregards_passported_applicants_capital
    )
    capital = where(
        passported_capital_disregarded | (has_uc_award & disregards_uc_capital),
        0,
        benunit("council_tax_reduction_assessable_capital", period),
    )
    capital_eligible = capital <= ctr.means_test.capital_limit
    return (
        working_age
        * is_household_head_benunit
        * would_claim
        * capital_eligible
        * preliminary_award
    )


def local_non_dep_deductions(
    benunit,
    period,
    individual_deduction_variable,
    one_deduction_for_uc_couples=True,
):
    # The local schemes still charge only the non-dependants of other
    # families. Non-dependants within a family's own benefit unit, now
    # eligible for the national schemes, are left out here until each
    # council's aggregation is brought into line.
    person = benunit.members
    deductions = person(individual_deduction_variable, period) * (
        in_other_non_liable_family(person, period)
    )
    deduction_for_benunit = benunit.max(deductions)
    if not one_deduction_for_uc_couples:
        has_uc = benunit("universal_credit", period) > 0
        deduction_for_benunit = where(
            has_uc,
            benunit.sum(deductions),
            deduction_for_benunit,
        )
    is_benunit_head = benunit.members("is_benunit_head", period)
    deductions_to_count = is_benunit_head * benunit.project(deduction_for_benunit)
    deductions_in_household = benunit.max(
        benunit.members.household.sum(deductions_to_count)
    )
    # A non-dependant of two or more jointly liable people is apportioned
    # equally between them (SI 2012/2885 Sch 1 para 8(5)).
    share = benunit("council_tax_reduction_joint_liability_share", period)
    # No deduction from an applicant who, or whose partner, is blind or gets a
    # qualifying disability benefit, whatever other claimants in the household
    # get (the councils' schemes follow SI 2012/2886 Sch para 30(6)).
    applicant_exempt = benunit(
        "council_tax_reduction_applicant_has_non_dep_exemption", period
    )
    return where(
        applicant_exempt, 0, (deductions_in_household - deduction_for_benunit) * share
    )


def normal_gross_income_non_dep_deduction(
    person,
    period,
    ctr,
    in_scheme_area,
    exempt_income_based_benefits=True,
    exempt_uc_no_earned_income=True,
    assess_adults_separately=False,
):
    """The deduction a non-dependant brings under one council's scheme.

    It depends on the non-dependant alone. Whether a claimant's award uses it
    (the claimant's own scheme) and whether the claimant is exempt from
    non-dependant deductions are decided per claimant family.
    """
    gross_income_components = [
        "employment_income",
        "self_employment_income",
        "property_income_after_finance_costs",
        "private_pension_income",
        "savings_interest_income",
        # Normal gross income includes exempt returns. Dataset normalization
        # separates these from ordinary interest without changing that gross.
        "tax_free_savings_income",
        "dividend_income",
        "individual_savings_account_dividend_income",
        "state_pension",
        # Normal gross income includes maintenance, although it is exempt
        # from income tax (Default Scheme Sch para 30(2), (9)).
        "spousal_maintenance_income",
    ]
    earned_income_components = [
        "employment_income",
        "self_employment_income",
    ]
    gross_income = add(person, period, gross_income_components)
    earned_income = add(person, period, earned_income_components)
    hours = person("weekly_hours", period)
    if assess_adults_separately:
        # A couple is banded on joint gross income. Other adults bring
        # their own gross income, and hours are always individual.
        couple_member = person("is_claimant_or_partner", period)
        couple_gross_income = person.benunit.sum(gross_income * couple_member)
        gross_income = max_(0, where(couple_member, couple_gross_income, gross_income))
    else:
        gross_income = person.benunit.sum(gross_income)
        earned_income = person.benunit.sum(earned_income)
        hours = person.benunit.max(hours)
    weekly_gross_income = gross_income / WEEKS_IN_YEAR
    in_remunerative_work = hours >= ctr.non_dep_deduction.remunerative_work_hours
    weekly_deduction = where(
        in_remunerative_work,
        ctr.non_dep_deduction.amount.calc(weekly_gross_income),
        ctr.non_dep_deduction.amount.calc(0),
    )
    full_time_student = is_full_time_student_non_dep(person, period)
    # No deduction for a non-dependant "who is on" Income Support, income-based
    # JSA or income-related ESA: an award payable to them (Default Scheme Sch
    # para 2(3)-(4)). Of a couple, only the payee is on the couple's award, and
    # another member of their benefit unit's award never counts.
    income_based_benefit = (
        person("is_on_income_support", period)
        | person("is_on_income_based_jsa", period)
        | person("is_on_income_related_esa", period)
    )
    has_uc = person.benunit("universal_credit", period) > 0
    if assess_adults_separately:
        income_based_benefit |= person("is_on_pension_credit", period)
        has_uc = (has_uc & person("is_uc_assessed_claimant", period)) | (
            person("universal_credit_reported", period) > 0
        )
    else:
        income_based_benefit |= person.benunit("pension_credit", period) > 0
    no_earned_income = earned_income <= 0
    exempt = (
        full_time_student
        | (exempt_income_based_benefits & income_based_benefit)
        | (exempt_uc_no_earned_income & has_uc & no_earned_income)
    )
    return in_scheme_area * where(exempt, 0.0, weekly_deduction * WEEKS_IN_YEAR)

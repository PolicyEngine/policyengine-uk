from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    apportioned_non_dependant_deductions,
    resides_with_every_joint_occupier,
)
from policyengine_uk.variables.household.demographic.highest_education import (
    EducationType,
)
from policyengine_uk.variables.household.income._householder_rent import (
    hb_ctr_commercial_payer,
    householder_rent_facts_known,
)


def _can_count_for_other_tenants(person, period):
    """SSI 2012/319 reg 3(2)(e) and SI 2012/2885 reg 9(2)(e) exclude
    commercial payers only for the applicant or partner they pay. Keep
    the household-wide exclusion where both facts are unknown."""
    residence = person.benunit("non_dependant_normally_resides_with", period)
    sharer = person.benunit(
        "liable_for_share_of_household_rent", period
    ) & ~person.benunit("benunit_contains_household_head", period)
    return (
        householder_rent_facts_known(person, period)
        & person.household.any(sharer)
        & (residence != residence.possible_values.HOUSEHOLD_HEAD_FAMILY)
    )


def commercial_payer_to_head_only(person, period):
    return hb_ctr_commercial_payer(person, period) & _can_count_for_other_tenants(
        person, period
    )


def in_other_non_liable_family(person, period):
    """Whether an adult outside the liable families could be a non-dependant
    of at least one applicant (SI 2012/2885 reg 9(2)(a), (d)-(e))."""
    return (
        ~person.benunit("council_tax_reduction_claimant_benunit", period)
        & ~person.benunit("liable_for_share_of_household_rent", period)
        & (
            ~hb_ctr_commercial_payer(person, period)
            | _can_count_for_other_tenants(person, period)
        )
    )


def is_full_time_student_non_dep(person, period):
    return (person("current_education", period) != EducationType.NOT_IN_EDUCATION) | (
        person("in_HE", period)
    )


def council_tax_reduction_joint_liability_non_dep_deductions(
    benunit, period, family_amount, other_only, own_in_unit=0
):
    """Each family's deductions for the household's non-dependants, before
    the applicant's exemption (``family_amount``, each family's deduction
    for its own non-dependant members; ``own_in_unit``, the part of it for
    the non-dependants within the family's own benefit unit). Only the
    other joint tenants share the additional amount for someone who pays
    the head commercially (``other_only``).

    A non-dependant of every joint occupier is apportioned equally between
    the liable people (SI 2012/2885 Sch 1 para 8(5); WSI 2013/3029 Sch 1 para
    3(5) and Sch 6 para 5(5); SSI 2021/249 reg 90(5); SSI 2012/319 reg
    48(5)), each family bearing one person's part as for the council tax
    itself (council_tax_reduction_joint_liability_share): each family has
    every other family's deductions and its own in-unit ones, times that
    share. Where no family other than the household head's shares the rent,
    that is every non-dependant, as before.

    Where one does, another family's non-dependant can instead reside with
    only some of the joint occupiers (non_dependant_normally_resides_with).
    That one is apportioned equally between the liable people among those
    joint occupiers, and one who resides with only one of them is deducted in
    full from that family, a couple included: the model cannot tell whether
    both partners are named tenants liable under LGFA 1992 s.6 (when the
    literal para 8(5) would split it between them) or liable only as spouses
    (s.9).
    """
    person = benunit.members
    family_head = person("is_benunit_head", period)
    counted = family_head * benunit.project(family_amount)
    every = resides_with_every_joint_occupier(benunit, period)
    in_household = benunit.max(person.household.sum(counted * every))
    own = where(benunit.any(every), family_amount, 0)
    share = benunit("council_tax_reduction_joint_liability_share", period)
    of_every_joint_occupier = (in_household - own + own_in_unit) * share
    of_some_joint_occupiers = apportioned_non_dependant_deductions(
        benunit,
        period,
        counted * ~every,
        equally=True,
        other_only=family_head * benunit.project(other_only),
    )
    return of_every_joint_occupier + of_some_joint_occupiers


def applicant_has_universal_credit(benunit, period):
    """Whether the Council Tax Reduction applicant has the benefit unit's
    Universal Credit award (council_tax_reduction_universal_credit_award),
    including a modelled award whose payment is nil. The award belongs to
    its single or joint claimants."""
    return benunit("council_tax_reduction_universal_credit_award", period)


def legacy_council_tax_reduction(
    benunit,
    period,
    ctr,
    working_age,
    non_dep_deductions_variable,
    additional_applicable_income=0,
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
        passported_capital_disregarded,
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

    def family_deduction(amounts):
        if one_deduction_for_uc_couples:
            return benunit.max(amounts)
        has_uc = benunit("universal_credit", period) > 0
        return where(has_uc, benunit.sum(amounts), benunit.max(amounts))

    shared = family_deduction(
        deductions * ~commercial_payer_to_head_only(person, period)
    )
    # A non-dependant of two or more jointly liable people is apportioned
    # equally between them (SI 2012/2885 Sch 1 para 8(5)); see
    # council_tax_reduction_joint_liability_non_dep_deductions.
    non_dependants = council_tax_reduction_joint_liability_non_dep_deductions(
        benunit, period, shared, family_deduction(deductions) - shared
    )
    # No deduction from an applicant who, or whose partner, is blind or gets a
    # qualifying disability benefit, whatever other claimants in the household
    # get (the councils' schemes follow SI 2012/2886 Sch para 30(6)).
    applicant_exempt = benunit(
        "council_tax_reduction_applicant_has_non_dep_exemption", period
    )
    return where(applicant_exempt, 0, non_dependants)


def normal_gross_income_non_dep_deduction(
    person,
    period,
    ctr,
    in_scheme_area,
    exempt_income_based_benefits=True,
    exempt_uc_no_earned_income=True,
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
    weekly_benunit_gross_income = person.benunit.sum(gross_income) / WEEKS_IN_YEAR
    weekly_benunit_earned_income = person.benunit.sum(earned_income) / WEEKS_IN_YEAR
    benunit_weekly_hours = person.benunit.max(person("weekly_hours", period))
    in_remunerative_work = (
        benunit_weekly_hours >= ctr.non_dep_deduction.remunerative_work_hours
    )
    weekly_deduction = where(
        in_remunerative_work,
        ctr.non_dep_deduction.amount.calc(weekly_benunit_gross_income),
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
        | (person.benunit("pension_credit", period) > 0)
    )
    has_uc = person.benunit("universal_credit", period) > 0
    no_earned_income = weekly_benunit_earned_income <= 0
    exempt = (
        full_time_student
        | (exempt_income_based_benefits & income_based_benefit)
        | (exempt_uc_no_earned_income & has_uc & no_earned_income)
    )
    return in_scheme_area * where(exempt, 0.0, weekly_deduction * WEEKS_IN_YEAR)

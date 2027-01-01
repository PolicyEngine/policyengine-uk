from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import occupied_value
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    deduction_per_family,
    has_earned_income,
    lives_elsewhere,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._suspended_floor import (
    add_suspended_floor_months,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    independent_partner_deductions,
    is_full_time_ctr_student,
    is_full_time_student_non_dep as is_full_time_student_non_dep,
    joint_liability_part,
    liable_only_as_spouse,
    oxford_working_age_scheme,
    shares_council_tax_with_head,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    council_tax_reduction_deductions_by_residence,
    council_tax_reduction_young_person_deductions,
    lives_only_with_occupier_not_liable_for_council_tax,
    resides_with_every_joint_occupier,
)
from policyengine_uk.variables.household.income._householder_rent import (
    commercial_payer_to_head_only,
    ctr_commercial_payer,
    disallowed_householder_rent,
)


# The benefits that a deduction depends on have no values in the model before
# 2015-16, so no applicant has a modelled reduction to take one from.
FIRST_YEAR_OF_DEDUCTIONS = 2015


def is_independent_ctr_joint_tenant(person, period):
    # The ordinary rent formula only flags claimants and partners. An adult
    # flagged outside that group has an independently held tenancy.
    return (
        person("is_liable_for_household_rent", period)
        & ~person("is_claimant_or_partner", period)
        & (person("age", period) >= 18)
    )


def joint_tenant_non_dependant_of_head(person, period):
    """SI 2012/2885 reg 9(2)(d) is subject to reg 9(3)(a)(i)-(ii)."""
    # Reg 9(3) preserves the family exclusion in (2)(a). A joint tenant
    # can be outside the applicant's family within the same benefit unit.
    in_head_unit = person.benunit("benunit_contains_household_head", period)
    in_unit_non_dep = person(
        "is_benefit_unit_non_dependant_for_council_tax_reduction", period
    )
    return (
        person("council_tax_reduction_liable_person", period)
        & (~in_head_unit | in_unit_non_dep)
        & disallowed_householder_rent(person, period)
    )


def scottish_working_age_excludes_young_person(person, period, parameters):
    """SSI 2021/249 regs 6–8 use the UC young person test even when
    another family is responsible. Reg 8(3)(a) restores a person paying
    a close relative or paying under a non-commercial agreement.
    """
    scotland = is_scotland_scheme(person.household("country", period))
    scheme = parameters(period).gov.local_authorities.scotland.council_tax_reduction
    # The young person rule has no value before the first Scottish scheme.
    if not (scotland.any() and scheme.working_age.in_effect):
        return np.zeros_like(scotland)
    return (
        scotland
        & scheme.working_age.young_person_follows_universal_credit
        & person("is_qualifying_young_person_for_universal_credit", period)
        & ~disallowed_householder_rent(person, period)
    )


def young_person_of_claiming_family(person, period):
    """A Child Benefit young person aged 18 or over whose own family can claim,
    in a home where another family can claim too. They belong to their own
    family (SI 2012/2885 reg 9(2)(a) and equivalents) and are a non-dependant
    of every other applicant they live with. Someone liable for the council
    tax, or paying the householder commercially, follows reg 9(2)(d) or (e)."""
    claims = person.benunit("council_tax_reduction_claimant_benunit", period)
    families = person.household.sum(person("is_benunit_head", period) * claims)
    return (
        claims
        & (families > 1)
        & person("is_child_or_qualifying_young_person_for_child_benefit", period)
        & (person("age", period) >= 18)
        & ~person("council_tax_reduction_liable_person", period)
        & ~ctr_commercial_payer(person, period)
    )


def in_other_non_liable_family(person, period):
    """Whether an adult outside the liable families could be a non-dependant
    of at least one applicant (SI 2012/2885 reg 9(2)(a), (d)-(e) and the Welsh
    and Scottish equivalents). The eligibility for a non-dependant deduction
    uses this, for the national and local schemes alike."""
    # Merton para 9(2)(a), (d) excludes the applicant's own family and
    # joint tenants. An excluded student's child in another family can
    # still be the applicant's non-dependant, even if that family pays rent.
    return (
        ~person.benunit("council_tax_reduction_claimant_benunit", period)
        & ~shares_council_tax_with_head(person, period)
        & (
            ~ctr_commercial_payer(person, period)
            | commercial_payer_to_head_only(person, period)
        )
    )


def disregarded_for_child_benefit(person, period):
    # LGFA 1992 Sch 1 para 3 covers an adult "in respect of whom another
    # person is entitled to child benefit". Entitlement needs a claim
    # (SSAA 1992 s.1(1)). An election against payment preserves it (s.13A).
    return (
        (person("age", period) >= 18)
        & ~person("is_claimant_or_partner", period)
        & (add(person, period, ["child_benefit_respective_amount"]) > 0)
        & person.benunit("would_claim_child_benefit", period)
    )


def disregarded_for_council_tax_discount_by_non_dep_rule(person, period):
    """Whether the rule for persons disregarded for the council tax discount
    ends this non-dependant's deduction: SI 2012/2885 Sch 1 para 8(8)(b), WSI
    2013/3029 Sch 1 para 3(8)(b) and Sch 6 para 5(8)(b), SSI 2012/319 reg
    48(8)(b) and SSI 2021/249 reg 90(8)(b).

    The rule leaves out "a student to whom paragraph 4 of that Schedule
    refers", whom the full-time student exemption covers instead. STUDENTS_ETC
    and is_relevant_person_for_council_tax_exemption put those students with
    other people, so neither they nor is_disregarded_for_council_tax_discount
    are read here. A foreign language assistant, for example, is such a student
    (SI 1992/548 art 4) without being a full-time student. An apprentice isn't
    one: paragraph 4 names apprentices beside students. So STUDENTS_ETC counts
    for somebody entered as an apprentice."""
    category = person("council_tax_liability_disregard_category", period)
    return (
        disregarded_for_child_benefit(person, period)
        | (category == category.possible_values.SEVERELY_MENTALLY_IMPAIRED)
        | (
            (category == category.possible_values.STUDENTS_ETC)
            & person("is_apprentice", period)
        )
        | person("has_other_council_tax_discount_disregard", period)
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
    48(5)). Each family bears one share of the other families' deductions
    and its own in-unit ones. The deduction can be divided between fewer
    people than the tax (joint_liability_part). If the non-dependant lives
    with only some of the joint occupiers, only those occupiers share it.
    """
    person = benunit.members
    family_head = person("is_benunit_head", period)
    counted = family_head * benunit.project(family_amount)
    # Merton paras 9(1), 29(5) and 30(5). A student can host a
    # non-dependant even when the scheme excludes them from the split.
    # Council tax liability includes independent tenants and joint owners.
    sharers = benunit.any(shares_council_tax_with_head(person, period))
    every = resides_with_every_joint_occupier(benunit, period, sharers=sharers)
    in_household = occupied_value(
        benunit, benunit.max(person.household.sum(counted * every))
    )
    # For a shared deduction, remove the applicant's own family but keep
    # their in-unit non-dependants. A restricted deduction is routed below.
    own_family = where(benunit.any(every), family_amount - own_in_unit, 0)
    # The partner exception for the bill (Sch 1 para 7(4)) is absent
    # from para 8(5). Retain the existing treatment of entered shares.
    name = "council_tax_reduction_joint_liability_share"
    bill_share = benunit(name, period)
    supplied = is_supplied_input(benunit, name, period, bill_share)
    spouse_only = liable_only_as_spouse(person, period)
    share = where(
        oxford_working_age_scheme(benunit, period)
        | (independent_partner_deductions(benunit, period) & (not supplied))
        | benunit.any(person.household.any(spouse_only)),
        joint_liability_part(benunit, period),
        bill_share,
    )
    of_every_joint_occupier = (in_household - own_family) * share
    of_some_joint_occupiers = council_tax_reduction_deductions_by_residence(
        benunit,
        period,
        counted,
        family_head * benunit.project(other_only),
        sharers=sharers,
    )
    return of_every_joint_occupier + of_some_joint_occupiers


def household_non_dep_deductions(benunit, period, amounts, both_members_of_couple):
    """Each family's deductions for the household's non-dependants, from the
    deduction each person brings under one scheme (``amounts``), before the
    applicant's exemption. Each non-dependant counts for every liable
    applicant they normally reside with, by default all of them, whether in
    the applicant's own benefit unit or another (reg 9(1))."""
    person = benunit.members
    amounts = amounts * ~lives_only_with_occupier_not_liable_for_council_tax(
        person, period
    )
    # Another family's school leaver has fewer people to share the deduction.
    young_person = young_person_of_claiming_family(person, period)

    def per_family(counted):
        return deduction_per_family(
            benunit, period, amounts * counted, both_members_of_couple
        )

    # Reg 9(3)(a) restores the joint tenant for the payee alone. Keep that
    # couple's deduction out of the shared amounts.
    joint_tenant = joint_tenant_non_dependant_of_head(person, period)
    head_only = per_family(joint_tenant)
    # Recompute the couple's maximum without a commercial payer before
    # apportioning. Only the difference is exclusive to the other tenants when
    # the payer's partner is a non-dependant too.
    commercial = commercial_payer_to_head_only(person, period)
    family_amount = per_family(~joint_tenant & ~young_person)
    shared = per_family(~joint_tenant & ~young_person & ~commercial)
    # Members of the applicant's own family are not its non-dependants (reg
    # 9(2)(a)); the non-dependants in its benefit unit are. The other tenants
    # alone already bear the commercial payer's deduction, including when the
    # payer belongs to their unit.
    in_unit = person("is_benefit_unit_non_dependant_for_council_tax_reduction", period)
    own_in_unit = per_family(~joint_tenant & in_unit & ~commercial)
    head_deduction = occupied_value(
        benunit,
        benunit.max(
            person.household.sum(
                person("is_benunit_head", period) * benunit.project(head_only)
            )
        ),
    )
    deductions = (
        council_tax_reduction_joint_liability_non_dep_deductions(
            benunit, period, shared, family_amount - shared, own_in_unit
        )
        + council_tax_reduction_young_person_deductions(
            benunit,
            period,
            amounts * young_person,
            benunit.any(shares_council_tax_with_head(person, period)),
        )
        + benunit("benunit_contains_household_head", period) * head_deduction
    )
    # Residence-based shares have no household to draw on for an empty unit.
    return occupied_value(benunit, deductions)


def applicant_has_universal_credit(benunit, period):
    """Whether the Council Tax Reduction applicant has the benefit unit's
    Universal Credit award (council_tax_reduction_universal_credit_award),
    including a modelled award whose payment is nil. The award belongs to
    its single or joint claimants."""
    return benunit("council_tax_reduction_universal_credit_award", period)


def legacy_council_tax_reduction(
    benunit,
    period,
    parameters,
    ctr,
    working_age,
    non_dep_deductions_variable,
    additional_applicable_income=0,
    disregards_universal_credit_capital=False,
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
    # (its Schedule 10 para 8); each scheme says whether it does. Newham's
    # para 8 also covered an applicant entitled to Universal Credit in some
    # years (disregards_universal_credit_capital).
    passported_capital_disregarded = (
        relevant_income_based_benefit
        & ctr.means_test.disregards_passported_applicants_capital
    )
    universal_credit_capital_disregarded = (
        has_uc_award & disregards_universal_credit_capital
    )
    capital = where(
        passported_capital_disregarded | universal_credit_capital_disregarded,
        0,
        benunit("council_tax_reduction_assessable_capital", period),
    )
    capital_eligible = capital <= ctr.means_test.capital_limit
    reduction = (
        working_age
        * is_household_head_benunit
        * would_claim
        * capital_eligible
        * preliminary_award
    )
    return add_suspended_floor_months(
        benunit,
        period,
        parameters,
        reduction,
        liability * ctr.maximum_support_rate - non_dep_deductions,
        ctr.means_test.withdrawal_rate,
        working_age,
    )


def has_local_non_dep_uc_award(benunit, period):
    # A positive payment also represents an award supplied directly as input.
    return (benunit("universal_credit_pre_benefit_cap", period) > 0) | (
        benunit("universal_credit", period) > 0
    )


def local_non_dep_deductions(
    benunit,
    period,
    individual_deduction_variable,
    one_deduction_for_uc_couples=True,
):
    """A claiming family's non-dependant deductions under one council's
    scheme, in the shape of council_tax_reduction_non_dep_deductions. Each
    eligible person is a non-dependant of every liable applicant they normally
    reside with, by default all of them (para 9 of each scheme, the Default
    Scheme's wording; non_dependant_normally_resides_with): another family's
    adult, or an adult in the claiming family's own benefit unit who is not
    its applicant, partner or a child or young person."""
    person = benunit.members
    deductions = person(individual_deduction_variable, period)
    # Only one deduction for a couple, the higher (para 30(3) of each scheme;
    # Oxford para 44), except where the couple has an award of Universal
    # Credit in the schemes that keep the Default Scheme's exception. Any
    # other adult in a family is a non-dependant in their own right.
    each_member_of_uc_couple = False
    if not one_deduction_for_uc_couples:
        couple_assessed_for_uc = benunit.any(
            person("is_uc_assessed_claimant", period)
            & person("is_claimant_or_partner", period)
        )
        each_member_of_uc_couple = couple_assessed_for_uc & has_local_non_dep_uc_award(
            benunit, period
        )
    # A non-dependant of two or more jointly liable people is apportioned
    # equally between them (Merton para. 30(5), Kingston para. 30A(5), Newham
    # para. 30B(5), Default Scheme para. 30(5), Oxford para. 45), and one who
    # resides with only one of them is that one's alone.
    non_dependants = household_non_dep_deductions(
        benunit, period, deductions, each_member_of_uc_couple
    )
    # Only a family that claims bears deductions; a non-dependant's own family
    # does not.
    claims = benunit("council_tax_reduction_claimant_benunit", period)
    # No deduction from an applicant who, or whose partner, is blind or gets a
    # qualifying disability benefit, whatever other claimants in the household
    # get (the councils' schemes follow SI 2012/2886 Sch para 30(6)).
    applicant_exempt = benunit(
        "council_tax_reduction_applicant_has_non_dep_exemption", period
    )
    return where(applicant_exempt, 0, claims * non_dependants)


def normal_gross_income_non_dep_deduction(
    person,
    period,
    ctr,
    in_scheme_area,
    exempt_income_based_benefits=True,
    exempt_uc_no_earned_income=True,
    additional_gross_income=0,
    exempt_if_disregarded_for_discount=True,
    use_either_partners_work=False,
    link_hospital_stays=True,
):
    """The deduction a non-dependant brings under one council's scheme.

    It depends on the non-dependant alone. Whether a claimant's award uses it
    (the claimant's own scheme) and whether the claimant is exempt from
    non-dependant deductions are decided per claimant family.
    """
    if period.start.year < FIRST_YEAR_OF_DEDUCTIONS:
        return np.zeros(person.count)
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
    gross_income = (
        add(person, period, gross_income_components) + additional_gross_income
    )
    # A couple's joint income (para 30(4) of each scheme; Oxford para 44);
    # another adult in the family is a non-dependant in their own right, on
    # their own income.
    claimant_or_partner = person("is_claimant_or_partner", period)
    couple_gross_income = person.benunit.sum(gross_income * claimant_or_partner)
    weekly_gross_income = (
        where(claimant_or_partner, couple_gross_income, gross_income) / WEEKS_IN_YEAR
    )
    # Paras 10 and 30(1)(a) test each person's own hours. Oxford para 44
    # uses either partner's work, even if that worker is exempt under para 47.
    in_remunerative_work = (
        person("weekly_hours", period) >= ctr.non_dep_deduction.remunerative_work_hours
    )
    if use_either_partners_work:
        in_remunerative_work = in_remunerative_work | (
            claimant_or_partner
            & person.benunit.any(claimant_or_partner & in_remunerative_work)
        )
    weekly_deduction = where(
        in_remunerative_work,
        ctr.non_dep_deduction.amount.calc(max_(0, weekly_gross_income)),
        ctr.non_dep_deduction.amount.calc(0),
    )
    full_time_student = is_full_time_ctr_student(person, period)
    # No deduction for a non-dependant "who is on" Income Support, State
    # Pension Credit, income-based JSA or income-related ESA (para 30(8)(a)).
    # A person is on income-based JSA or income-related ESA when it is payable
    # to them (Default Scheme Sch para 2(3)-(4)) and on Income Support when in
    # receipt of it (para 2(1)); the model reads State Pension Credit the same
    # way. Of a couple, only the payee is on the couple's award, and another
    # member of their benefit unit is on it only through an award of their own.
    income_based_benefit = (
        person("is_on_income_support", period)
        | person("is_on_income_based_jsa", period)
        | person("is_on_income_related_esa", period)
        | person("is_on_pension_credit", period)
    )
    # The model tests each joint claimant's own earned income. UC reg.
    # 22(1)(b) calculates the award on combined earnings. Reg. 52 defines
    # earned income. Merton para. 30(8)(c) and Kingston para. 30A(8)(c)
    # refer to the person, and Newham para. 30B(8)(c) to the non-dependant.
    assessed_uc_claimant = person("is_uc_assessed_claimant", period) & ~person(
        "uc_is_ineligible_partner", period
    )
    entitled_to_uc = assessed_uc_claimant & has_local_non_dep_uc_award(
        person.benunit, period
    )
    universal_credit_without_earned_income = entitled_to_uc & ~has_earned_income(
        person, period
    )
    # Merton 30(8)(b), Kingston 30A(8)(b) and Newham 30B(8)(b) exclude
    # a person "to whom Schedule 1 to the 1992 Act applies (persons
    # disregarded for purposes of discount)". Oxford 47 (footnote 18)
    # covers "a person disregarded for the purposes of council tax discount".
    # Merton 30(7), Kingston 30A(7), Newham 30B(7) and Oxford 47 make no
    # deduction for someone who lives elsewhere and link hospital stays
    # for the deduction (Oxford footnote 16).
    exempt = (
        full_time_student
        | lives_elsewhere(person, period)
        | (
            link_hospital_stays
            & person("hospital_linked_stays_exceed_52_weeks", period)
        )
        | (
            exempt_if_disregarded_for_discount
            & disregarded_for_council_tax_discount_by_non_dep_rule(person, period)
        )
        | (exempt_income_based_benefits & income_based_benefit)
        | (exempt_uc_no_earned_income & universal_credit_without_earned_income)
    )
    return in_scheme_area * where(exempt, 0.0, weekly_deduction * WEEKS_IN_YEAR)

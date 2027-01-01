from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.additional.pension_credit_housing_costs_deduction import (
    joint_debt,
)
from policyengine_uk.utils.single_precision import exact_pence, exact_weekly_pence
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    has_earned_income,
    non_dependant_weekly_deduction,
)
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    LOANS_BEGAN,
    gets_legacy_benefit,
    loan_payable_share,
    on_pension_credit_route,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    _sum_of_rounded_shares,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
    commercial_agreement,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)

# £1 billion. It keeps the sums below in whole pence for an endless debt.
MOST_DEBT_IN_PENCE = 1e11


def owner_exempt(person, period, p, before_closure=False):
    """IS Sch 3 para 18(7), JSA Sch 2 para 17(7), ESA Sch 6 para 19(7)
    and SPC Sch II para 14(7)."""
    uc_without_earnings = (
        person("is_uc_assessed_claimant", period)
        & (person.benunit("universal_credit_pre_benefit_cap", period) > 0)
        & ~has_earned_income(person, period)
    )
    if before_closure:
        # A UC award starting at abolition cannot exempt an adult on earlier
        # ESA days. Earlier closures already put the adult on UC for the whole year.
        moves = (
            ~person.benunit("would_claim_uc", period)
            & person.benunit("claims_uc_at_legacy_closure", period)
            & ~person.benunit("legacy_benefits_closed", period)
        )
        uc_without_earnings = uc_without_earnings & (
            ~moves | person("smi_esa_assessment_phase", period)
        )
    # A work-related activity group award can also lack a support component.
    esa_assessment = person("is_on_income_related_esa", period) & person(
        "smi_esa_assessment_phase", period
    )
    if not before_closure:
        # The assessment phase exempts nobody after ESA ends. Someone who moves to
        # UC without earnings is exempt through UC.
        esa_assessment = esa_assessment & (
            person("esa_income_payable_share", period) == 1
        )
    under_25 = person("age", period) < p.income_related_benefit_age_limit
    return (
        person("is_in_full_time_education", period)
        | person("is_on_pension_credit", period)
        | (
            under_25
            & (
                person("is_on_income_support", period)
                | person("is_on_income_based_jsa", period)
                | esa_assessment
                | uc_without_earnings
            )
        )
    )


def pays_the_owner(person, period):
    """A boarder or lodger who pays on a commercial basis and is not a close
    relative of the householder."""
    paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    return (
        ((paid > 0) | person("pays_rent_to_householder", period))
        & commercial_agreement(person, period)
        & ~close_relative_of_householder(person, period)
    )


class support_for_mortgage_interest_non_dependant_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Support for Mortgage Interest deductions for non-dependants"
    documentation = (
        "What the family's non-dependants take off its Support for Mortgage "
        "Interest loan in a full year, on Income Support, income-based "
        "Jobseeker's Allowance, income-related Employment and Support Allowance "
        "or Pension Credit. The loan formula leaves it out on Universal Credit. "
        "It is worked out for each family whose mortgage debt is entered, "
        "whoever is the household head, and is nil for any other family. (If "
        "the home also has rent, the head's family is taken to be liable for "
        "it unless shares are entered.) Nil before 2018-19, when the loans "
        "began. For Pension Credit in a home with eligible housing costs, "
        "families with costs or qualifying debt share each deduction by costs "
        "plus interest on capped debt before excess income. Only the loan "
        "share is shown here, averaged over the interest-rate periods, and the "
        "exemptions are those of Pension Credit. The exception is a home where "
        "another adult works 16 hours a week or more and also has entered leave "
        "pay or a reported Income Support, income-based JSA or income-related "
        "ESA award: the model doesn't read the weeks, so the loan and the costs "
        "each bear a deduction of their own. "
        "Otherwise weekly amounts and income bands follow Housing Benefit. "
        "For all four owner benefits, operations alone do not exempt a son "
        "or daughter. Enter is_in_full_time_education for full-time students, "
        "and only if they study full time for the whole tax year; otherwise "
        "leave it false. "
        "An education level alone or a missing full-time entry leaves the "
        "deduction in place. Where the costs don't share the deduction, only "
        "the assessment phase exempts under-25s on income-related ESA "
        "(smi_esa_assessment_phase). "
        "The non-dependants are "
        "the adults of the household outside the family, and adults in it who "
        "are not the claimant, their partner or a child or young person. "
        "Boarders and lodgers who pay on a "
        "commercial basis and are not close relatives do not count, nor does "
        "anyone in their family. "
        "If several families in the household have a debt entered, they are "
        "co-owners: none of their claimants and partners is a non-dependant of "
        "another. Outside the Pension Credit housing costs calculation, "
        "each deduction is shared among owners for whom the person "
        "is a non-dependant, in proportion to "
        "the debts entered, each part to the nearest penny a week. A debt above "
        "£131,072 is stored to about a penny and a half, so a co-owner's part "
        "of each deduction can then be a penny a week, 52p a year, too high or "
        "too low. A family "
        "that shares liability for rent with the owner does not count either. "
        "Nil for a family that gets Housing Benefit, such as a shared owner who "
        "also pays rent: its non-dependants already reduce that benefit."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/3",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/3/paragraph/18",
        "https://www.legislation.gov.uk/uksi/1996/207/regulation/2",
        "https://www.legislation.gov.uk/uksi/1996/207/schedule/2/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/71",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/6/paragraph/19",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/14",
    )

    def formula(benunit, period, parameters):
        if period.start.year < LOANS_BEGAN:
            return benunit.empty_array()
        capital = benunit("support_for_mortgage_interest_loan_capital", period)
        owes = capital > 0
        if not owes.any():
            return benunit.empty_array()
        shared = joint_debt(benunit, period, parameters) > 0
        if shared.any():
            shared = shared & on_pension_credit_route(benunit, period)
        if shared.any():
            loan_share = benunit("pension_credit_loan_deduction", period)
            if not (owes & ~shared).any():
                return loan_share
        else:
            loan_share = benunit.empty_array()
        person = benunit.members
        couple = person("is_claimant_or_partner", period)
        owner_family = benunit.project(owes)
        # Who counts: IS Regs reg. 3, JSA Regs reg. 2, ESA Regs reg. 71 and SPC
        # Regs Sch. II para. 1(4) to (7). They leave out a co-owner, someone
        # jointly liable for rent, the partner of either, and a commercial
        # lodger with their household.
        lodging_family = person.benunit.any(pays_the_owner(person, period))
        # As in Housing Benefit, a share of the rent makes a joint occupier,
        # whether it is entered or follows from who is liable.
        rents = benunit("share_of_household_rent", period) > 0
        tenant = couple & benunit.project(rents)
        non_dependant = person.household.any(owner_family) & where(
            owner_family,
            person("is_benefit_unit_non_dependant_for_legacy_benefits", period),
            ~lodging_family,
        )
        p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        chargeable = non_dependant & (person("age", period) >= p.age_threshold)
        weekly = non_dependant_weekly_deduction(person, period, parameters)
        base = chargeable * exact_weekly_pence(weekly * WEEKS_IN_YEAR) / 100
        # One deduction for a couple, the higher (IS Regs Sch. 3 para. 18(3)).
        first_of_couple = couple & (
            person.get_rank(
                person.benunit, person.benunit.members_position, condition=couple
            )
            == 0
        )
        # Joint occupiers share each deduction by the housing costs that each of
        # them pays, to the nearest penny (para. 18(5)).
        debt = where(owes, min_(exact_pence(capital), MOST_DEBT_IN_PENCE), 0)
        total_debt = household_total_over_families(benunit, debt, owes)

        # A tenant shares liability only with those owners who also pay rent.
        # Other adults' deductions still use all the owners' debts.
        def shares(exempt):
            amounts = base * ~exempt
            higher = benunit.project(benunit.max(amounts * couple))
            amounts = where(couple, first_of_couple * higher, amounts)
            result = _sum_of_rounded_shares(
                benunit, [(amounts * ~tenant, debt, total_debt)]
            )
            if (tenant & (amounts > 0)).any():
                liable_debt = household_total_over_families(
                    benunit, debt, owes & ~rents
                )
                result += where(
                    ~rents & (liable_debt > 0),
                    _sum_of_rounded_shares(
                        benunit, [(amounts * tenant, debt, max_(liable_debt, 1))]
                    ),
                    0,
                )
            return result

        deductions = shares(owner_exempt(person, period, p))
        legacy = gets_legacy_benefit(benunit, period)
        share = loan_payable_share(benunit, period, legacy)
        ends_at_closure = owes & (share > 0) & (share < 1)
        if ends_at_closure.any():
            # A co-owner can still have a full year's loan.
            earlier = owner_exempt(person, period, p, before_closure=True)
            deductions = where(ends_at_closure, shares(earlier), deductions)
        # None if the claimant or partner is blind or gets a benefit such as
        # Attendance Allowance (para. 18(6)).
        exempt = benunit("housing_benefit_non_dep_deductions_claimant_exempt", period)
        # None for someone whose deduction comes off the family's Housing
        # Benefit, such as a shared owner's (para. 18(7)(e); SPC para. 14(7)(dd)).
        taken_off_rent = benunit("housing_benefit_pre_benefit_cap", period) > 0
        standalone = where(owes & ~exempt & ~taken_off_rent, deductions, 0)
        return where(shared, loan_share, standalone)

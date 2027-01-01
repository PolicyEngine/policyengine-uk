"""Who brings a deduction from Pension Credit housing costs, and how much.

State Pension Credit Regulations 2002 (SI 2002/1792), Schedule II. Each clause of
paragraphs 1, 2 and 14 that takes someone out is a condition of its own here, in
the order of the law. The regulations for Northern Ireland (SR 2003/28) had the
same words in 2015.

Where an entry points to an exception without settling it, there is no deduction.
Where nothing points to one, the general rule applies.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_by
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
    universal_credit_award,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_full_time_student_non_dep,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    _joint_occupiers_by_residence,
    _sum_of_rounded_shares,
    resides_with_every_joint_occupier,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
    commercial_agreement,
    ctr_commercial_payer,
    direct_rent_weights,
)
from policyengine_uk.variables.household.income.pays_rent_to_householder import (
    household_total_over_families,
)


def _or_partner(person, period, condition):
    """Whether ``condition`` holds for the person or for their partner."""
    couple = person("is_claimant_or_partner", period)
    return condition | (couple & person.benunit.any(condition & couple))


class NonDependants:
    """Paragraph 1(4) to (9): who is a non-dependant of which claimant.

    Joint occupiers have eligible costs or qualifying loan capital.
    """

    def __init__(self, benunit, period, pays_costs, limits):
        person = benunit.members
        couple = person("is_claimant_or_partner", period)
        exception = person("pension_credit_non_dependant_exception", period)
        kinds = exception.possible_values
        self.benunit = benunit
        self.period = period
        self.pays_costs = pays_costs

        # 1(5)(a): "a partner of the claimant". Schedule III paragraph 1(8)
        # adds any additional spouse in a polygamous marriage.
        additional_spouse = _or_partner(
            person, period, exception == kinds.ADDITIONAL_SPOUSE
        )
        # 1(5)(a): "any person under the age of 20 for whom the claimant or the
        # claimant's partner is responsible". Schedule II doesn't say who is
        # responsible. The model takes everyone under 20 in the claimant's own
        # family, in education or not.
        responsible_for = person("age", period) < limits.own_family_age_limit
        # 1(5)(b): a live-in carer from a charity that charges for the care,
        # and 1(5)(c): the carer's partner.
        charity_carer = _or_partner(person, period, exception == kinds.CHARITY_CARER)

        # 1(6), opening words: a close relative is never taken out by (6).
        close_relative = close_relative_of_householder(person, period)
        # 1(6)(a): "liable to make payments on a commercial basis to the
        # claimant or the claimant's partner". The model records payments to the
        # household head. A lodger who pays only the head brings no deduction
        # for another joint occupier either.
        lodger = ctr_commercial_payer(person, period)
        # 1(6)(b) was taken out in October 2003: a resident landlord counts.

        # 1(7)(a): "jointly occupies the claimant's dwelling" as (i) a co-owner,
        # and 1(7)(b): the co-owner's partner. A family that enters costs of its
        # own is a joint occupier too.
        co_owner = _or_partner(person, period, exception == kinds.CO_OWNER) | (
            couple & benunit.project(pays_costs)
        )
        # 1(7)(a)(ii): "jointly liable with the claimant or the claimant's
        # partner to make payments to a landlord", and 1(7)(b). The household
        # head's family always counts as liable, even in an owned home, so both
        # sides must be: see deductions.
        tenant = person("is_liable_for_household_rent", period) | (
            couple & (person.benunit("share_of_household_rent", period) > 0)
        )
        self.joint_tenant = _or_partner(person, period, tenant)
        self.tenant_family = benunit.any(couple & tenant)

        # 1(6)(c): "a member of the household of" a lodger. That is the lodger's
        # family, unless it is itself a joint occupier's, and anyone entered so.
        joint_occupier_family = self.tenant_family | benunit.any(couple & co_owner)
        lodger_household = (
            benunit.project(benunit.any(lodger) & ~joint_occupier_family)
            | _or_partner(person, period, exception == kinds.LODGER_HOUSEHOLD)
        ) & ~close_relative

        # 1(8): people don't live together "if each person is separately liable
        # to make payments in respect of his occupation of the dwelling to the
        # landlord". A family with a landlord's bill of its own may be. Whether
        # the claimant owes the same landlord isn't known. The household's own
        # rent is the head's, unless the claimant is a tenant too.
        # Where the entries say that the payer is the householder's close
        # relative, or that the agreement with the householder isn't commercial,
        # the householder gets the rent. It is no landlord's bill, and 1(6)
        # doesn't take the payer out.
        own_bill, household_bill = _landlord_bills(benunit, period)
        commercial = couple & commercial_agreement(person, period) & ~close_relative
        has_landlord = (
            benunit.project(benunit.any(commercial) & ~pays_costs) & ~close_relative
        )
        separately_liable = benunit.project(own_bill) & has_landlord
        self.pays_household_rent = benunit.project(household_bill) & has_landlord

        for_anyone = ~(
            additional_spouse | charity_carer | lodger | co_owner | lodger_household
        )
        self.counts_in_own_family = for_anyone & ~couple & ~responsible_for
        self.counts_in_other_family = for_anyone & ~separately_liable
        self.any = (
            benunit.project(pays_costs) & self.counts_in_own_family
        ) | self.counts_in_other_family & person.household.any(
            benunit.project(pays_costs)
        )

    def deductions(self, amounts, share):
        """Paragraph 14(5): each family's part of the deductions. ``amounts``
        has one deduction a year for each person."""
        benunit, period = self.benunit, self.period
        position = benunit.members.household.members_position
        residence = benunit.members.benunit(
            "non_dependant_normally_resides_with", period
        )
        every = resides_with_every_joint_occupier(
            benunit, period, rent_liable=self.pays_costs
        )
        groups = _joint_occupiers_by_residence(
            benunit, period, rent_liable=self.pays_costs
        )
        amounts = amounts * self.any
        total = np.zeros(benunit.count)
        for place in np.unique(position[amounts > 0]):
            # One person in each household, seen by every family in it.
            here = position == place
            lives_here = _anyone(benunit, here & every)
            for value, families in groups:
                lives_here = lives_here | (
                    families & _anyone(benunit, here & ~every & (residence == value))
                )
            # 1(8): a claimant who isn't a tenant beside a family that is.
            separately_liable = ~self.tenant_family & _anyone(
                benunit, here & self.pays_household_rent
            )
            counts = where(
                benunit.any(here),
                benunit.any(here & self.counts_in_own_family),
                _anyone(benunit, here & self.counts_in_other_family)
                & lives_here
                & ~separately_liable,
            )
            # 1(7)(a)(ii): not for a claimant who is a tenant too.
            jointly_liable = self.tenant_family & _anyone(
                benunit, here & self.joint_tenant
            )
            claimant = self.pays_costs & counts & ~jointly_liable
            # "having regard to ... the proportion of the housing costs ...
            # payable by each of them", to the nearest penny.
            total_cost = household_total_over_families(benunit, share, claimant)
            total = total + _sum_of_rounded_shares(
                benunit,
                [
                    (
                        where(here, amounts, 0),
                        share * claimant,
                        where(total_cost > 0, total_cost, 1),
                    )
                ],
            )
        return total


def _anyone(benunit, condition):
    """For each family, whether ``condition`` holds for anyone in the household."""
    return benunit.any(benunit.members.household.any(condition))


def _landlord_bills(benunit, period):
    """Whether a family outside the household's tenancy has rent of its own to
    pay, beyond what its members pay the household head, and whether the head's
    family has rent to pay."""
    person = benunit.members
    liable = benunit.any(person("is_liable_for_household_rent", period))
    # For a family outside the tenancy this weight is its own bill.
    _, own_bill, _, _ = direct_rent_weights(benunit, period)
    head_family = benunit("benunit_contains_household_head", period)
    paid_to_head = benunit.sum(
        add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    )
    household_bill = head_family & (benunit("benunit_rent", period) > paid_to_head)
    return ~liable & (own_bill > 0), household_bill


def claimant_exempts_everyone(benunit, period):
    """Paragraph 14(6): no deduction at all if the claimant or partner is blind
    or receives one of these benefits."""
    person = benunit.members
    exempt = (
        # (a) "certified as severely sight impaired or blind"
        person("is_blind", period)
        # (b)(i) attendance allowance, and (ia) pension age disability payment,
        # which is entered as attendance allowance
        | (person("attendance_allowance_for_annual_tests", period) > 0)
        # (b)(ii) the care component of disability living allowance, and (iia) of
        # Scottish adult disability living allowance, which is entered the same way
        | (person("dla_sc", period) > 0)
        # (b)(iii) the daily living component of personal independence payment
        | (person("pip_dl", period) > 0)
        # (b)(iiia) the daily living component of adult disability payment
        | (person("adp_daily_living", period) > 0)
        # (b)(iv) armed forces independence payment
        | (person("armed_forces_independence_payment", period) > 0)
    )
    return benunit.any(person("is_claimant_or_partner", period) & exempt)


def deduction_for_each_person(
    benunit, awards, period, limits, pays_costs, debt=None, leave_rate=None
):
    """Paragraphs 2 and 14(1) to (4), (7) and (8): the deduction a year for each
    person, if they are a non-dependant. A couple's one deduction is on one of
    the partners.

    ``awards`` is the same families in the temporary branch, for everything that
    can depend on a benefit award. Entries with a list of values, such as
    current_education, must come from ``benunit``: read directly in a branch they
    are plain text, which equals none of the values."""
    # ``debt`` and ``leave_rate``: in a home with a mortgage loan, pay for leave
    # counts for the share of the year that it covers at this weekly rate.
    person = benunit.members
    claimants = awards.members
    couple = person("is_claimant_or_partner", period)
    age = person("age", period)
    exception = person("pension_credit_non_dependant_exception", period)
    kinds = exception.possible_values
    support = person("income_support_reported", period)
    jsa = person("jsa_income_reported", period)
    esa = person("esa_income_reported", period)
    uc = person("universal_credit_reported", period)
    pension_credit = person("pension_credit_reported", period)
    uc_claimant = claimants("is_uc_assessed_claimant", period)

    # Paragraph 2(1): 16 hours a week or more. Weekly hours are the usual ones,
    # which is the average that (2) to (5) ask for.
    enough_hours = person("weekly_hours", period) >= limits.remunerative_work_hours
    # 2(6): not in remunerative work on income support or an income-based
    # jobseeker's allowance. Income-related ESA is not in this list.
    on_support_or_jsa = (
        (support > 0)
        | (jsa > 0)
        | claimants("is_on_income_support", period)
        | claimants("is_on_income_based_jsa", period)
    )
    # 2(7): nor on maternity, paternity or similar leave, or off sick. Pay for
    # part of the year counts for the whole year, except beside a loan.
    leave_pay = add(
        person,
        period,
        [
            "statutory_maternity_pay",
            "statutory_paternity_pay",
            "statutory_sick_pay",
            "maternity_allowance",
        ],
    )
    on_leave = leave_pay > 0
    working = enough_hours & ~on_support_or_jsa & ~on_leave

    # 14(1) and (2): the highest amount for someone in remunerative work unless
    # their gross weekly income is in a lower band, and the lowest amount for
    # everyone else. 14(4): partners' incomes are added together.
    income = _gross_income(awards, period, support, jsa, esa, uc, pension_credit)
    weekly = where(working, income / WEEKS_IN_YEAR, 0)
    amounts = limits.amount.calc(max_(0, weekly)) * WEEKS_IN_YEAR
    if debt is not None and debt.any():
        part = (
            on_leave
            & enough_hours
            & ~on_support_or_jsa
            & person.household.any(benunit.project(debt > 0))
        )
        if part.any():
            # "on any day on which" somebody is on leave: average the days.
            band = limits.amount.calc(max_(0, where(part, income / WEEKS_IN_YEAR, 0)))
            away = min_(1, leave_pay / (WEEKS_IN_YEAR * leave_rate))
            average = away * amounts / WEEKS_IN_YEAR + (1 - away) * band
            amounts = where(part, np.round(average, 2) * WEEKS_IN_YEAR, amounts)

    # 14(7)(a): "the dwelling occupied as his home is normally elsewhere"
    home_elsewhere = exception == kinds.HOME_ELSEWHERE
    # 14(7)(b): "in receipt of a training allowance paid in connection with youth
    # training"
    training_allowance = exception == kinds.YOUTH_TRAINING_ALLOWANCE
    # 14(7)(c): "a full-time student", which regulation 1(2) takes from regulation
    # 61(1) of the Income Support regulations: under pensionable age, not a child
    # or qualifying young person, and under 19 only on a course of advanced
    # education. That turns on the person's own age and course. So a pupil of 18 or
    # 19 brings a deduction, also as somebody's partner or in a family of their own.
    # Without an entry the model takes everyone of 18 or 19 to be in advanced
    # education. Before 6 December 2018 a student who
    # worked in the summer vacation could count, and (cc) let out every student
    # whose claimant was 65: the model never counts one.
    # An entry says whether the course is full-time, and enrolment counts only
    # without one. An entry for anyone in the simulation counts for everyone in it
    # (issue #3350): whoever has none then counts as not studying.
    name = "is_in_full_time_education"
    attendance = person(name, period)
    entered = is_supplied_input(person, name, period, attendance)
    course = person("current_education", period)
    levels = course.possible_values
    below_advanced = person("is_in_approved_training", period) | (
        (course != levels.TERTIARY) & (course != levels.NOT_IN_EDUCATION)
    )
    # is_child_or_qualifying_young_person_for_child_benefit is false for the head
    # and the partner of a family, since nobody gets Child Benefit for themselves.
    # Someone who left school and went to university in one year is a qualifying
    # young person until 31 August only, so for the year they count as a student.
    pupil = (
        ~person("in_HE", period)
        & below_advanced
        & (
            person("is_qualifying_young_person_for_child_benefit", period)
            | (age < limits.advanced_education_age_limit)
        )
    )
    # Somebody entered as not in education has training alone. Regulation 61(1) asks
    # for a "course of study at an educational establishment".
    training_only = (
        supplied_by(person, "current_education", period)
        & (course == levels.NOT_IN_EDUCATION)
        & ~person("in_HE", period)
    )
    student = (
        where(entered, attendance, is_full_time_student_non_dep(person, period))
        & ~person("is_SP_age", period)
        & ~pupil
        & ~training_only
    )
    # 14(7)(d), (g) and (h) apply under the age of 25.
    young = age < limits.income_related_benefit_age_limit
    # 14(7)(d): income support or an income-based jobseeker's allowance
    young_on_support_or_jsa = young & on_support_or_jsa
    # 14(7)(dd): a deduction in a pension-age Housing Benefit claim
    housing_benefit = deducted_by_housing_benefit(benunit, awards, period, pays_costs)
    # 14(7)(e) applies independently of a Housing Benefit deduction.
    patient = lives_elsewhere(person, period) | person(
        "hospital_linked_stays_exceed_52_weeks", period
    )
    # 14(7)(f): "in receipt of state pension credit"
    on_pension_credit = (pension_credit > 0) | claimants("is_on_pension_credit", period)
    # 14(7)(g): income-related employment and support allowance "which does not
    # include an amount under section 4(4)", the support component, "or is not a
    # member of the work-related activity group". Regulation 1(2) defines a member
    # as a claimant who "has or is treated as having limited capability for work",
    # and everyone with the support component has that. So an award with the
    # component brings a deduction. Until 2 April 2017, and for older claims since
    # (SI 2017/204, Schedule 2), the words let out an award without either
    # component. The model knows about the support component alone, and an assumed
    # one doesn't count.
    has_component = claimants("esa_includes_support_component", period)
    component_entered = has_component & is_supplied_input(
        claimants, "esa_includes_support_component", period, has_component
    )
    on_esa = (esa > 0) | claimants("is_on_income_related_esa", period)
    young_on_esa = young & on_esa & ~component_entered
    # 14(7)(h) and (9): "entitled to an award of universal credit which is
    # calculated on the basis that he does not have any earned income". The model
    # sees the entitlement of a family that hasn't entered a claim. An entered
    # award of income-related ESA with the support component says that there is no
    # such claim, as long as that allowance is payable all year (until 2025-26).
    on_esa_instead = (
        on_esa
        & component_entered
        & (claimants("esa_income_payable_share", period) >= 1)
    )
    on_uc = (uc > 0) | (
        uc_claimant
        & (claimants.benunit("universal_credit_pre_benefit_cap", period) > 0)
        & ~on_esa_instead
    )
    young_on_uc = (
        young & on_uc & (claimants("uc_individual_earned_income", period) <= 0)
    )

    exempt = (
        home_elsewhere
        | training_allowance
        | student
        | young_on_support_or_jsa
        | housing_benefit
        | patient
        | on_pension_credit
        | young_on_esa
        | young_on_uc
    )
    amounts = where(exempt | (age < limits.age_threshold), 0, amounts)
    # 14(3): one deduction for partners, the higher of the two.
    first = person.get_rank(benunit, benunit.members_position, condition=couple) == 0
    higher = benunit.project(benunit.max(amounts * couple))
    return where(couple, first * higher, amounts)


def _gross_income(benunit, period, support, jsa, esa, uc, pension_credit):
    """Paragraph 14(2), (4) and (8): yearly gross income, joint for partners. The
    payments that (8) leaves out are not in the sum, or have no input.

    Every amount is taken in whole pence. Stored 32-bit amounts that make exactly
    £266 a week can otherwise add up to a little less, and fall below that limit."""
    person = benunit.members
    couple = person("is_claimant_or_partner", period)
    uc_claimant = person("is_uc_assessed_claimant", period)
    gross = sum(
        whole_pence(amount)
        for amount in (
            person("housing_benefit_non_dep_gross_income", period),
            support,
            jsa,
            esa,
            uc,
            pension_credit,
            person("child_benefit_reported", period),
            person("child_tax_credit_reported", period),
            person("working_tax_credit_reported", period),
        )
    )
    # A reported award is already in gross. Add a calculated family award once,
    # only where neither partner reports it.
    child = whole_pence(benunit("child_benefit", period)) * ~benunit.any(
        couple & (person("child_benefit_reported", period) > 0)
    )
    award = whole_pence(universal_credit_award(benunit, period))
    award = award * ~benunit.any(uc > 0)
    couple_uc = benunit.any(couple & uc_claimant)
    # Tax credit reports can establish an existing claim. Use its calculated
    # amount in place of the report, counting each family award only once.
    credits = 0
    for name in ("pension_credit", "working_tax_credit", "child_tax_credit"):
        calculated = whole_pence(benunit(name, period))
        reported = benunit.sum(couple * whole_pence(person(f"{name}_reported", period)))
        credits = credits + where(calculated > 0, calculated - reported, 0)
    joint = benunit.project(
        benunit.sum(gross * couple) + child + credits + award * couple_uc
    )
    single = gross + uc_claimant * benunit.project(award * ~couple_uc)
    return where(couple, joint, single) / 100


def deducted_by_housing_benefit(benunit, awards, period, pays_costs):
    """Paragraph 14(7)(dd): someone "in respect of whom a deduction in the
    calculation of a rent rebate or allowance falls to be made under regulation
    55" of the pension-age Housing Benefit regulations, in any claim in the home.
    A deduction under the working-age regulations doesn't count."""
    person = benunit.members
    couple = person("is_claimant_or_partner", period)
    pension_age_claim = awards("housing_benefit_pension_age_regulations_apply", period)
    liable = benunit.any(person("is_liable_for_household_rent", period))
    # A calculated claim. Housing Benefit works out deductions even for owners
    # without rent, and only a claim with eligible rent can use one.
    claim = (
        pension_age_claim
        & awards("would_claim_housing_benefit", period)
        & awards("housing_benefit_eligible", period)
    )
    if claim.any():
        claim = (
            claim
            & (awards("housing_benefit_eligible_rent", period) > 0)
            & (awards("housing_benefit_non_dep_deductions", period) > 0)
        )
        deducted = (
            awards.members("household_benefits_individual_non_dep_deduction", period)
            > 0
        ) & _lives_with(benunit, period, claim, liable)
    else:
        deducted = benunit.project(claim)
    # A reported award has probably had the deductions taken already.
    reported = (
        pension_age_claim
        & (liable | pays_costs)
        & benunit.any(couple & (person("housing_benefit_reported", period) > 0))
    )
    if reported.any():
        own_award = couple & benunit.project(reported)
        deducted = deducted | (
            _lives_with(benunit, period, reported, liable | pays_costs) & ~own_award
        )
    # Housing Benefit takes a single deduction for a couple.
    return deducted | (couple & person.benunit.any(couple & deducted))


def _lives_with(benunit, period, families, joint_occupiers):
    """Whether each person, if a non-dependant, lives with one of ``families``."""
    person = benunit.members
    residence = person.benunit("non_dependant_normally_resides_with", period)
    every = resides_with_every_joint_occupier(
        benunit, period, rent_liable=joint_occupiers
    )
    lives_with = every & person.household.any(benunit.project(families))
    for value, hosts in _joint_occupiers_by_residence(
        benunit, period, rent_liable=joint_occupiers
    ):
        lives_with = lives_with | (
            ~every
            & (residence == value)
            & person.household.any(benunit.project(families & hosts))
        )
    return lives_with

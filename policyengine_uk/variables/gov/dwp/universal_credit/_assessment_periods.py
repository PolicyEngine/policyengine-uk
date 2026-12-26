"""Universal Credit in each assessment period, for families with student
income.

Student income counts in some assessment periods and not in others (Universal
Credit Regulations 2013 reg. 68(1)). The benefit cap, deductions for debts and
Scotland's Council Tax Reduction each compare an amount with the award of one
period, so for these families the model works them out period by period and
adds them up. It takes everything else to be the same in every period. A
family with no student income keeps the yearly calculation.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)

STUDENT_INCOME = "uc_student_income"


def in_period(person, period, periods, number):
    """Whether period ``number``, 0 to 11, is one of each person's ``periods``
    with student income. They run on from the first, round the year's end."""
    first = person("uc_student_income_first_assessment_period", period)
    return (number + 1 - first) % MONTHS_IN_YEAR < periods


def nearest_penny(amount):
    """Half a penny or more counts as a penny, and less as nothing (reg. 6(1)).
    A thousandth of a penny allows for 32-bit storage of the year's amounts."""
    pence = np.round(np.asarray(amount, dtype=np.float64) * 100, 2)
    return np.floor(pence + 0.5) / 100


def supplied(benunit, period, variables):
    """Whether a caller supplies any of these totals."""
    return any(
        is_supplied_input(benunit, variable, period, benunit(variable, period))
        for variable in variables
    )


def unearned_income(benunit, period, parameters, leave_out=()):
    """What the uc_unearned_income formula gives, less the sources left out."""
    p = parameters(period).gov.dwp.universal_credit.means_test
    return add_for_members(
        benunit,
        period,
        [name for name in p.income_definitions.unearned if name not in leave_out],
        benunit.members("is_uc_assessed_claimant", period),
    )


def counted_student_income(benunit, period, parameters):
    """The student income that uc_unearned_income includes, per person.

    A total that a caller supplies, or that a reform works out another way,
    stands as it is. Nothing says that it includes student income, so none
    comes off it.
    """
    p = parameters(period).gov.dwp.universal_credit.means_test
    person = benunit.members
    counted = (
        (STUDENT_INCOME in p.income_definitions.unearned)
        * max_(0, person(STUDENT_INCOME, period))
        * person("is_uc_assessed_claimant", period)
    )
    if not (counted > 0).any():
        return counted
    if supplied(benunit, period, ["uc_unearned_income"]):
        return np.zeros_like(counted)
    modelled = np.asarray(unearned_income(benunit, period, parameters), np.float32)
    return counted * benunit.project(benunit("uc_unearned_income", period) == modelled)


def monthly_award_before_student_income(benunit, period, parameters):
    """Round each reg. 22 deduction separately under regs. 6 and 73."""
    p = parameters(period).gov.dwp.universal_credit.means_test
    maximum = benunit("uc_maximum_amount", period).astype(np.float64)
    earnings = benunit("uc_earned_income", period).astype(np.float64)
    other = unearned_income(
        benunit, period, parameters, leave_out=[STUDENT_INCOME]
    ).astype(np.float64)
    return max_(
        0,
        nearest_penny(maximum / MONTHS_IN_YEAR)
        - nearest_penny(p.reduction_rate * earnings / MONTHS_IN_YEAR)
        - nearest_penny(other / MONTHS_IN_YEAR),
    )


def award_and_student_income(benunit, period, parameters):
    """The award in an assessment period without student income, and the
    student income in each of the twelve."""
    person = benunit.members
    periods = np.clip(
        person("uc_student_income_assessment_periods", period), 1, MONTHS_IN_YEAR
    )
    # The yearly student amount already consists of whole monthly pennies.
    annual = counted_student_income(benunit, period, parameters)
    income = np.rint(annual.astype(np.float64) * 100 / periods) / 100
    award = monthly_award_before_student_income(benunit, period, parameters)
    income = np.stack(
        [
            benunit.sum(income * in_period(person, period, periods, number))
            for number in range(MONTHS_IN_YEAR)
        ]
    )
    return award, income


def adds_up(amounts, total):
    """Whether the amounts for the periods add up to the year's total, but for
    32-bit storage. They need not where a reform works out the total."""
    return np.isclose(amounts.sum(axis=0), total, rtol=1e-6, atol=0.01)


# A caller who supplies one of these fixes the award for the year.
AWARD_TOTALS = ["uc_income_reduction", "universal_credit_pre_benefit_cap"]


def stands_as_supplied(benunit, period, variables):
    """Whether a caller supplies any of these totals, asked without working
    them out. The formulas behind an award need this: ``supplied`` reads the
    totals first, which for them would be a circle."""
    return any(
        supplied_input(benunit, variable, period) is not None for variable in variables
    )


def has_entered_payment(benunit, period):
    """Whether a caller supplies a payment of Universal Credit for each family."""
    payment = supplied_input(benunit, "universal_credit", period)
    return np.zeros(benunit.count, bool) if payment is None else payment > 0


def student_income_reduction(benunit, period, parameters):
    """What student income takes off the award the model works out."""
    award, income = award_and_student_income(benunit, period, parameters)
    return min_(award, income).sum(axis=0)


def spread_over_awards(total, awards):
    """A year's total, shared out in proportion to the periods' awards. A
    period with no award has none of it."""
    year = awards.sum(axis=0)
    return where(year > 0, total * awards / where(year > 0, year, 1), 0)


def awards_by_period(benunit, period, parameters):
    """The award before the benefit cap in each assessment period, and the
    families to use it for: those with student income whose periods add up to
    their award for the year. None if nobody has student income, or if a caller
    supplies the award or the income reduction: that total stands for the year."""
    student_income = counted_student_income(benunit, period, parameters)
    if not (student_income > 0).any() or supplied(benunit, period, AWARD_TOTALS):
        return None
    award, income = award_and_student_income(benunit, period, parameters)
    awards = max_(0, award - income)
    known = (benunit.sum(student_income) > 0) & adds_up(
        awards, benunit("universal_credit_pre_benefit_cap", period)
    )
    return known, awards


def periods_with_award(benunit, period, parameters, has_award):
    """Whether each family has an award in each of the twelve assessment
    periods. ``has_award`` says so for the year. It stands for every period
    unless student income ends the award in some."""
    by_period = awards_by_period(benunit, period, parameters)
    every = np.broadcast_to(has_award, (MONTHS_IN_YEAR, len(has_award)))
    if by_period is None:
        return every
    known, awards = by_period
    # The awards are whole pennies.
    awarded = awards >= 0.005
    return every & where(known & awarded.any(axis=0), awarded, True)


def benefit_cap_reductions_by_period(benunit, period, awards):
    """uc_benefit_cap_reduction in each assessment period with an award. The
    other welfare benefits, the cap and the childcare costs element are the
    same in each. In a year in which the cap is in operation for a part only,
    each period has that share of its reduction, as the year does."""
    other_benefits = benunit("uc_benefit_cap_welfare_benefits", period).astype(
        np.float64
    ) - benunit("universal_credit_pre_benefit_cap", period)
    cap = benunit("uc_benefit_cap", period).astype(np.float64)
    childcare = benunit("uc_childcare_element", period).astype(np.float64)
    excess = (
        awards
        + nearest_penny(other_benefits / MONTHS_IN_YEAR)
        - nearest_penny(cap / MONTHS_IN_YEAR)
    )
    childcare = nearest_penny(childcare / MONTHS_IN_YEAR)
    reductions = where(awards > 0, max_(excess - childcare, 0), 0)
    share = benunit("benefit_cap_share_of_year_in_operation", period)
    return where(share < 1, min_(reductions, awards) * share, reductions)


def without_student_income(benunit, period, variable):
    """A benefit-unit variable worked out with no student income for anyone.
    Amounts that a caller supplies stay as supplied."""
    return person_variable_with_inputs(
        benunit.simulation,
        period,
        {STUDENT_INCOME: np.zeros(benunit.members.count)},
        lambda people, period: people.simulation.populations["benunit"](
            variable, period
        ),
    )

"""Universal Credit in each assessment period, for families with student
income and for 2021-22, when the minimum income floor came back.

Student income counts in some assessment periods and not in others (Universal
Credit Regulations 2013 reg. 68(1)). The benefit cap, deductions for debts and
Scotland's Council Tax Reduction each compare an amount with the award of one
period, so for these families the model works them out period by period and
adds them up. It takes everything else to be the same in every period. A
family with no student income keeps the yearly calculation, except in 2021-22,
when the floor and the temporary increase changed within the year.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.single_precision import exact_amount, whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values
from policyengine_uk.utils.uc_suspension import claimant_earnings, suspended_months
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)

STUDENT_INCOME = "uc_student_income"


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
    # A total that a caller supplies stands, and holds no student income.
    counted = benunit.sum(counted_student_income(benunit, period, parameters))
    other = exact_amount(benunit("uc_unearned_income", period))
    if (counted > 0).any():
        other = where(
            counted > 0,
            unearned_income(benunit, period, parameters, leave_out=[STUDENT_INCOME]),
            other,
        )
    suspended = suspended_months(parameters, period)
    taper = p.reduction_rate
    if 0 < suspended < MONTHS_IN_YEAR:
        # In 2021-22 the first five months have no floor and the first
        # six have the uplift. Align student periods from the year's start.
        claimants = benunit.members("is_uc_assessed_claimant", period)
        actual = claimant_earnings(benunit, period)
        floor = add_for_members(
            benunit, period, ["uc_individual_earned_income"], claimants
        )
        months = np.arange(MONTHS_IN_YEAR)[:, None]
        uplift = parameters(
            period
        ).gov.dwp.universal_credit.standard_allowance.temporary_increase
        maximum = maximum + uplift.amount * (
            MONTHS_IN_YEAR * (months < uplift.months) - uplift.months
        )
        split = where(months < suspended, actual, floor).astype(np.float64)
        allowance = benunit("uc_work_allowance", period)

        # SI 2021/1283 regs 1-3 and SR 2021/302. With mid-month ends,
        # December is the first period ending on or after 24 November.
        def monthly(annual, path):
            values = assessment_period_values(
                benunit, period, annual, f"means_test.{path}", mid_month=True
            )
            return np.asarray(values)[:, None]

        taper = monthly(taper, "reduction_rate")
        if (allowance > 0).any() and not supplied(
            benunit, period, ["uc_work_allowance"]
        ):
            rates = p.work_allowance
            allowance = (
                (allowance > 0)
                * MONTHS_IN_YEAR
                * where(
                    benunit("uc_housing_costs_element", period) > 0,
                    monthly(rates.with_housing, "work_allowance.with_housing"),
                    monthly(rates.without_housing, "work_allowance.without_housing"),
                )
            )
        after_allowance = max_(0, split - allowance)
        use_split = floor > actual
        entered = supplied(benunit, period, ["uc_earned_income"])
        if entered:
            # Only reconstruct an annual total accounted for by the two
            # rates, applying the work allowance in each period (reg. 22).
            blend = after_allowance.mean(axis=0)
            use_split &= whole_pence(earnings) == whole_pence(blend)
        elif allowance.ndim == 2:
            gross = benunit("uc_earned_income_before_work_allowance", period)
            earnings = max_(0, gross - allowance)
        earnings = where(use_split, after_allowance, earnings)
    return max_(
        0,
        nearest_penny(maximum / MONTHS_IN_YEAR)
        - nearest_penny(taper * earnings / MONTHS_IN_YEAR)
        - nearest_penny(other / MONTHS_IN_YEAR),
    )


def award_before_student_income(benunit, period, parameters):
    """The year's award before student income: the sum of its periods."""
    monthly = monthly_award_before_student_income(benunit, period, parameters)
    return monthly.sum(axis=0) if monthly.ndim == 2 else monthly * MONTHS_IN_YEAR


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
        [benunit.sum(income * (periods > number)) for number in range(MONTHS_IN_YEAR)]
    )
    return award, income


def periods_with_an_award(benunit, period, parameters):
    """Whether each assessment period, April's first, has an award before the
    benefit cap and deductions."""
    award, income = award_and_student_income(benunit, period, parameters)
    return award - income > HALF_PENNY


def periods_in_payment(benunit, period, parameters):
    """Whether Universal Credit is in payment in each assessment period of a
    year. Only a year in which the income floor came back needs the periods. A
    payment that a caller enters stands for the whole year."""
    payment = benunit("universal_credit", period)
    whole_year = np.repeat((payment > 0)[None, :], MONTHS_IN_YEAR, axis=0)
    if not 0 < suspended_months(parameters, period) < MONTHS_IN_YEAR or supplied(
        benunit, period, ["universal_credit"]
    ):
        return whole_year
    return whole_year & periods_with_an_award(benunit, period, parameters)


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


def student_income_reduction(benunit, period, parameters):
    """What student income takes off the award the model works out."""
    award, income = award_and_student_income(benunit, period, parameters)
    return min_(award, income).sum(axis=0)


def spread_over_awards(total, awards):
    """A year's total, shared out in proportion to the periods' awards. A
    period with no award has none of it."""
    year = awards.sum(axis=0)
    return where(year > 0, total * awards / where(year > 0, year, 1), 0)


def awards_by_period(benunit, period, parameters, *, for_cap=False):
    """Monthly awards for students and, for the cap, returning income floors.

    Use only periods that add up to the modelled award. A supplied award
    or income reduction fixes the year without specifying its periods.
    """
    student_income = counted_student_income(benunit, period, parameters)
    use_periods = benunit.sum(student_income) > 0
    if np.any(for_cap) and 0 < suspended_months(parameters, period) < MONTHS_IN_YEAR:
        claimants = benunit.members("is_uc_assessed_claimant", period)
        floor = add_for_members(
            benunit, period, ["uc_individual_earned_income"], claimants
        )
        use_periods |= for_cap & (floor > claimant_earnings(benunit, period))
    if not use_periods.any() or supplied(benunit, period, AWARD_TOTALS):
        return None
    if (student_income > 0).any():
        award, income = award_and_student_income(benunit, period, parameters)
        awards = max_(0, award - income)
    else:
        # Only the returning floor needs periods. Avoid twelve member
        # aggregations of zero student income.
        awards = monthly_award_before_student_income(benunit, period, parameters)
    known = use_periods & adds_up(
        awards, benunit("universal_credit_pre_benefit_cap", period)
    )
    return known, awards


def benefit_cap_reductions_by_period(benunit, period, awards):
    """uc_benefit_cap_reduction in each assessment period with an award. The
    other welfare benefits, which are the total less the award whether the model
    or a caller gives the total, the cap and the childcare costs element are the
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

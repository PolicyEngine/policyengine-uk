"""Universal Credit in each assessment period, for families with student
income and for 2021-22, when the minimum income floor came back.

Student income counts in some assessment periods and not in others (Universal
Credit Regulations 2013 reg. 68(1)). The benefit cap, deductions for debts and
Scotland's Council Tax Reduction each compare an amount with the award of one
period, so for these families the model works them out period by period and
adds them up. Without student income the model uses annual amounts on each
side of any September change, except in 2021-22, when the floor and the
temporary increase changed within the year, and for the June 2023
childcare increase within a September assessment. A disabled child's
addition can also vary between assessment periods.
"""

from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values
from policyengine_uk.utils.uc_childcare_charges import uc_childcare_charges
from policyengine_uk.utils.uc_september import (
    APRIL_TO_AUGUST,
    calendar_periods,
    period_total,
    september_leavers,
    september_parts,
    weighted_amount,
)
from policyengine_uk.utils.uc_suspension import claimant_earnings, suspended_months
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_childcare_element import (
    childcare_adjustment,
    childcare_to_round,
)
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_individual_earned_income_before_mif import (
    uc_individual_earned_income_before_mif,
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


def allowance_adjustment_by_period(benunit, period, parameters):
    """Replace the average uplift in an annual total with each period's
    uplift, still in annual units. Entered totals include the same increase."""
    uplift = parameters(
        period
    ).gov.dwp.universal_credit.standard_allowance.temporary_increase
    if not uplift.amount or not 0 < uplift.months < MONTHS_IN_YEAR:
        return 0
    months = np.arange(MONTHS_IN_YEAR)[:, None]
    return uplift.amount * (MONTHS_IN_YEAR * (months < uplift.months) - uplift.months)


def whole_months(amount, rate):
    """How many monthly rates a year's addition holds, at most twelve."""
    if rate <= 0:
        return np.zeros_like(amount)
    return np.clip(np.rint(amount / rate), 0, MONTHS_IN_YEAR)


def disabled_child_adjustment(benunit, period, parameters):
    """Reg 24 additions in annual units less their annual totals, by month."""
    person = benunit.members
    low = "uc_individual_disabled_child_element"
    high = "uc_individual_severely_disabled_child_element"
    lower = person(low, period)
    higher = person(high, period)
    if not ((lower > 0) | (higher > 0)).any():
        return None
    child = parameters(period).gov.dwp.universal_credit.elements.child
    low_rate = child.disabled.amount
    high_rate = child.severely_disabled.amount
    partial = ((lower > 0) & (lower < np.float32(12 * low_rate))) | (
        (higher > 0) & (higher < np.float32(12 * high_rate))
    )
    if not partial.any():
        return None
    # Annual inputs and replacement formulas give no monthly breakdown.
    variables = benunit.simulation.tax_benefit_system.variables
    totals = ["uc_maximum_amount", "uc_disability_elements"]
    if any(variables[name].baseline_variable is not None for name in totals):
        return None
    if supplied(benunit, period, totals):
        return None
    # Keep the same shares on both sides of a school leaver's September.
    crossing = calendar_periods(person, period) == APRIL_TO_AUGUST
    if crossing.any():
        partial &= ~september_leavers(person, period, crossing)
    if not partial.any():
        return None
    # Dates are unknown. All children start together, higher months first,
    # then lower months, then months without an addition. A calculated
    # addition is a whole number of monthly rates, so it shows the months.
    month = np.arange(MONTHS_IN_YEAR)[:, None]
    higher_months = whole_months(higher, high_rate)
    lower_months = whole_months(lower, low_rate)
    start = np.minimum(higher_months, MONTHS_IN_YEAR - lower_months)
    adjustment = 0
    for name, amount, rate, count, first in (
        (high, higher, high_rate, higher_months, 0),
        (low, lower, low_rate, lower_months, start),
    ):
        active = partial & (amount > 0) & (count > 0) & (count < 12)
        if not active.any() or variables[name].baseline_variable is not None:
            continue
        if is_supplied_input(person, name, period, amount):
            continue
        covered = (month >= first) & (month < first + count)
        changes = np.where(active, covered * (12 * rate) - amount, 0)
        adjustment = adjustment + np.stack([benunit.sum(row) for row in changes])
    return adjustment if np.any(adjustment) else None


def element_adjustment(benunit, period, parameters):
    disability = disabled_child_adjustment(benunit, period, parameters)
    childcare = childcare_adjustment(benunit, period, parameters, disability)
    if disability is None:
        return childcare
    return disability if childcare is None else disability + childcare


def varies_by_month(benunit, period, disability):
    """The entitled families whose disabled child's addition covers some months.
    Without entitlement there is no maximum for a month's addition to raise."""
    entitled = benunit("uc_maximum_amount", period) > 0
    return entitled & (np.abs(disability) > HALF_PENNY).any(axis=0)


def childcare_rounding(benunit, period, parameters, disability):
    """What regs 6 and 34 add by rounding each month's childcare to a penny, in
    annual units. Only where a disabled child's addition covers some months."""
    costs = benunit("uc_childcare_element", period).astype(float)
    change = childcare_adjustment(benunit, period, parameters, disability)
    if change is not None:
        costs = costs + change
    exact = childcare_to_round(benunit, period, parameters, costs)
    rounded = nearest_penny(exact / MONTHS_IN_YEAR) * MONTHS_IN_YEAR
    return where(varies_by_month(benunit, period, disability), rounded - costs, 0)


def assessment_earnings(benunit, period, parameters):
    """Rebuild the claimants' earnings before subtracting the allowance."""
    person = benunit.members
    variables = benunit.simulation.tax_benefit_system.variables

    def fixed(group, name):
        return variables[name].baseline_variable is not None or supplied(
            group, period, [name]
        )

    if fixed(benunit, "uc_earned_income"):
        return exact_amount(benunit("uc_earned_income", period))
    before = "uc_earned_income_before_work_allowance"
    individual = "uc_individual_earned_income"
    actual = "uc_individual_earned_income_before_mif"
    if fixed(benunit, before):
        gross = exact_amount(benunit(before, period))
    else:
        earnings = exact_amount(person(individual, period))
        if not fixed(person, individual):
            net = exact_amount(person(actual, period))
            if not fixed(person, actual):
                net = uc_individual_earned_income_before_mif.formula(
                    person, period, parameters, pennies=True
                )
            # Keep a binding minimum income floor outside the suspension.
            suspended = suspended_months(parameters, period)
            floor = person(individual, period) > person(actual, period)
            if suspended and floor.any():
                floor = floor & (np.arange(MONTHS_IN_YEAR)[:, None] >= suspended)
            earnings = where(floor, earnings, net)
        claimant = person("is_uc_assessed_claimant", period)
        if earnings.ndim == 1:
            gross = benunit.sum(earnings * claimant)
        else:
            gross = np.stack([benunit.sum(row * claimant) for row in earnings])
    return max_(0, gross - exact_amount(benunit("uc_work_allowance", period)))


def rounded_taper(earnings, rate):
    """Reg 6. Keep annual pennies through the taper and division by twelve."""
    pence = np.round(earnings * 100 * rate / MONTHS_IN_YEAR, 9)
    return np.floor(pence + 0.5) / 100


def monthly_award_before_student_income(benunit, period, parameters):
    """Round each reg. 22 deduction separately under regs. 6 and 73."""
    p = parameters(period).gov.dwp.universal_credit.means_test
    maximum = benunit("uc_maximum_amount", period).astype(np.float64)
    # Without entitlement there is no maximum for a month's addition to raise.
    entitled = maximum > 0
    maximum = maximum + allowance_adjustment_by_period(benunit, period, parameters)
    disability = disabled_child_adjustment(benunit, period, parameters)
    childcare = childcare_adjustment(benunit, period, parameters, disability)
    if childcare is not None:
        maximum = maximum + childcare
    if disability is not None:
        varies = varies_by_month(benunit, period, disability)
        maximum = maximum + disability * entitled
        # Round the covered charge before adding it to the other elements,
        # which can themselves have fractional projected rates.
        maximum = maximum + childcare_rounding(benunit, period, parameters, disability)
    earnings = benunit("uc_earned_income", period).astype(np.float64)
    # A total that a caller supplies stands, and holds no student income.
    counted = benunit.sum(counted_student_income(benunit, period, parameters))
    other = where(
        counted > 0,
        unearned_income(benunit, period, parameters, leave_out=[STUDENT_INCOME]),
        exact_amount(benunit("uc_unearned_income", period)),
    )
    suspended = suspended_months(parameters, period)
    if 0 < suspended < MONTHS_IN_YEAR:
        # In 2021-22 the first five months have no floor and the first
        # six have the uplift.
        claimants = benunit.members("is_uc_assessed_claimant", period)
        actual = claimant_earnings(benunit, period)
        floor = add_for_members(
            benunit, period, ["uc_individual_earned_income"], claimants
        )
        months = np.arange(MONTHS_IN_YEAR)[:, None]
        split = where(months < suspended, actual, floor).astype(np.float64)
        if not supplied(benunit, period, ["uc_earned_income"]):
            earnings = where(
                floor > actual,
                max_(0, split - benunit("uc_work_allowance", period)),
                earnings,
            )
    taper = nearest_penny(p.reduction_rate * earnings / MONTHS_IN_YEAR)
    if disability is not None:
        exact = assessment_earnings(benunit, period, parameters)
        taper = where(varies, rounded_taper(exact, p.reduction_rate), taper)
    return max_(
        0,
        nearest_penny(maximum / MONTHS_IN_YEAR)
        - taper
        - nearest_penny(other / MONTHS_IN_YEAR),
    )


def calendar_awards(benunit, period, parameters):
    """Use each month's maximum and earnings before applying student income."""

    def monthly(group):
        values = monthly_award_before_student_income(group, period, parameters)
        return np.broadcast_to(values, (MONTHS_IN_YEAR, group.count))

    parts = september_parts(benunit, period, monthly)
    if parts is None:
        return monthly_award_before_student_income(benunit, period, parameters)
    early, late = parts
    return np.concatenate((early[:APRIL_TO_AUGUST], late[APRIL_TO_AUGUST:]))


def award_before_student_income(benunit, period, parameters):
    """The year's award before student income: the sum of its periods."""
    monthly = calendar_awards(benunit, period, parameters)
    if monthly.ndim == 2:
        return period_total(benunit, period, monthly)
    return monthly * MONTHS_IN_YEAR


def award_adds_up_months(benunit, period, parameters):
    """The families whose award is the sum of its months because a disabled
    child's addition covers some of them. An income reduction that a caller
    supplies, or that a reform replaces or switches off, stands for the year."""
    nobody = np.zeros(benunit.count, dtype=bool)
    disability = disabled_child_adjustment(benunit, period, parameters)
    if disability is None:
        return nobody
    reduction = benunit.simulation.tax_benefit_system.variables["uc_income_reduction"]
    if (
        reduction.baseline_variable is not None
        or reduction.is_neutralized
        or supplied(benunit, period, ["uc_income_reduction"])
    ):
        return nobody
    return varies_by_month(benunit, period, disability)


def award_if_claimed(benunit, period, parameters):
    """The award before the benefit cap for a family that claims: the maximum
    less the income reduction, or the sum of the months' awards where a disabled
    child's addition covers some of them. Rounding each month can make that sum
    pennies more than the maximum."""
    maximum = benunit("uc_maximum_amount", period)
    award = maximum - benunit("uc_income_reduction", period)
    varies = award_adds_up_months(benunit, period, parameters)
    if not varies.any():
        return award
    before = award_before_student_income(benunit, period, parameters)
    student = benunit("uc_student_income_reduction", period).astype(float)
    monthly = np.round(max_(0, before - np.round(student, 2)), 2)
    return where(varies, monthly, award)


def september_change(benunit, period, parameters):
    """Use the same course dates in both branches of a benefit unit."""
    person = benunit.members
    months = calendar_periods(person, period)
    crossing = months == APRIL_TO_AUGUST
    if not crossing.any():
        return benunit.any(crossing)
    leaver = benunit.any(september_leavers(person, period, crossing))
    pupil = benunit.any(crossing) & ~leaver
    if not pupil.any() or not (person("childcare_expenses", period) > 0).any():
        return leaver
    # For continuing pupils compare the covered costs, including a lower
    # limit on a sibling's costs. Use the original calendar even in a part.
    p = parameters(period).gov.dwp.universal_credit.elements.childcare
    charges = uc_childcare_charges(benunit, period, months=months)
    eligible = (person("uc_child_index", period) != -1) & (months > 0)
    counts = np.stack([benunit.sum(eligible), benunit.sum(eligible & ~crossing)])
    one, two = [
        assessment_period_values(
            benunit, period, p.cap[n], f"elements.childcare.cap.{n}"
        )[APRIL_TO_AUGUST]
        for n in ("1", "2")
    ]
    limits = select([counts == 0, counts == 1], [0, one], default=two)
    early, late = min_(charges * p.coverage_rate, limits * MONTHS_IN_YEAR)
    claimed = benunit("uc_childcare_element_claimed", period)
    return leaver | (pupil & claimed & (early != late))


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
    award = calendar_awards(benunit, period, parameters)
    # Reg. 68. Keep the April convention unless September changes the award.
    start = benunit.project(september_change(benunit, period, parameters)) * 6
    income = np.stack(
        [
            benunit.sum(income * ((number - start) % MONTHS_IN_YEAR < periods))
            for number in range(MONTHS_IN_YEAR)
        ]
    )
    return award, income


def periods_with_an_award(benunit, period, parameters):
    """Whether each assessment period, April's first, has an award before the
    benefit cap and deductions."""
    award, income = award_and_student_income(benunit, period, parameters)
    return award - income > HALF_PENNY


def periods_in_payment(benunit, period, parameters):
    """Whether Universal Credit is in payment in each assessment period of a
    year. Only a year in which the income floor came back needs the periods, and
    a family with a disabled child's addition in some of them. A payment that a
    caller enters stands for the whole year."""
    payment = benunit("universal_credit", period)
    whole_year = np.repeat((payment > 0)[None, :], MONTHS_IN_YEAR, axis=0)
    if supplied(benunit, period, ["universal_credit"]):
        return whole_year
    if 0 < suspended_months(parameters, period) < MONTHS_IN_YEAR:
        return whole_year & periods_with_an_award(benunit, period, parameters)
    if stands_as_supplied(benunit, period, ["universal_credit_pre_benefit_cap"]):
        return whole_year
    varies = award_adds_up_months(benunit, period, parameters)
    if not varies.any():
        return whole_year
    awarded = periods_with_an_award(benunit, period, parameters)
    return whole_year & (awarded | ~varies)


def adds_up(amounts, total, benunit, period):
    """Whether the amounts for the periods add up to the year's total, but for
    32-bit storage. They need not where a reform works out the total."""
    return np.isclose(
        period_total(benunit, period, amounts), total, rtol=1e-6, atol=0.01
    )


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
    amounts = min_(award, income)
    total = period_total(benunit, period, amounts)
    crossing = benunit.any(
        benunit.members("uc_pre_september_periods", period) == APRIL_TO_AUGUST
    )
    if not crossing.any():
        return total
    crossing &= september_change(benunit, period, parameters)
    # Keep the ordinary sum for pupils whose award is unchanged.
    early = amounts[:APRIL_TO_AUGUST].mean(axis=0) * MONTHS_IN_YEAR
    late = amounts[APRIL_TO_AUGUST:].mean(axis=0) * MONTHS_IN_YEAR
    combined = weighted_amount(early.astype(np.float32), late.astype(np.float32))
    return where(crossing, combined, total)


def spread_over_awards(benunit, period, total, awards):
    """A year's total, shared out in proportion to the periods' awards. A
    period with no award has none of it. In a part of the year before or after
    September, ``total`` is that part's own periods put on a yearly footing."""
    year = period_total(benunit, period, awards)
    return where(year > 0, total * awards / where(year > 0, year, 1), 0)


def awards_by_period(benunit, period, parameters):
    """The award before the benefit cap in each assessment period, and the
    families to use it for: those with student income, or with a disabled
    child's addition for a part of the year, whose periods add up to their award
    for the year. None if nobody has either, or if a caller supplies the award
    or the income reduction: that total stands for the year."""
    student_income = counted_student_income(benunit, period, parameters)
    varies = benunit.sum(student_income) > 0
    disability = disabled_child_adjustment(benunit, period, parameters)
    if disability is not None:
        varies = varies | (np.abs(disability) > HALF_PENNY).any(axis=0)
    if not varies.any() or supplied(benunit, period, AWARD_TOTALS):
        return None
    award, income = award_and_student_income(benunit, period, parameters)
    awards = max_(0, award - income)
    known = varies & adds_up(
        awards, benunit("universal_credit_pre_benefit_cap", period), benunit, period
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

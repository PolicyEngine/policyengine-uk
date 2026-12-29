import numpy as np
from policyengine_uk.utils.rank_members import rank_members


def charge_income(person, period, parameters, members=None):
    """Preserve whole-pound charge steps when Core stores income in float32."""
    tax = parameters(period).gov.hmrc.income_tax
    if not tax.rates.dividend_tax_credit:
        income = person("adjusted_net_income", period)
        if members is None:
            return income
        return person.benunit.sum(np.where(members, income, 0))

    from policyengine_uk.utils.income_tax_allocation import (
        adjusted_net_income_for_thresholds,
    )

    income = adjusted_net_income_for_thresholds(person, period, tax)
    if members is not None:
        income = np.round(person.benunit.sum(np.where(members, income, 0)), 6)
    # A ninth of a penny below a step can store as the step itself.
    # Use the preceding float only where that would change the whole pounds.
    stored = income.astype(np.float32)
    return np.where(
        np.floor(stored) > np.floor(income),
        np.nextafter(stored, np.float32(-np.inf)),
        stored,
    )


def charge_payer(person, period, members):
    """Rank eligible members by income, then recipient, age and head.

    Incomes are compared in whole pence. Before 2016-17 the dividend tax credit
    can part two of them by a ninth of a penny, so a family's incomes are
    compared exactly where all of them are known exactly."""
    income = np.rint(person("adjusted_net_income", period).astype(np.float64) * 100)
    tax = person.simulation.tax_benefit_system.parameters(period).gov.hmrc.income_tax
    if tax.rates.dividend_tax_credit:
        from policyengine_uk.utils.income_tax_allocation import (
            adjusted_net_income_and_whether_exact,
        )

        worked_out, exact = adjusted_net_income_and_whether_exact(person, period, tax)
        all_exact = ~person.benunit.any(members & ~exact)
        income = np.where(all_exact, np.round(worked_out * 100, 4), income)
    # ITEPA 2003 s. 681B: a partner must exceed the recipient’s income.
    no_award = person("child_benefit_reported", period) <= 0
    return (
        rank_members(person, period, members, -income, no_award, -person("age", period))
        == 0
    )


def child_benefit_charge_share(
    income: np.ndarray, phase_out_start: float, phase_out_end: float
) -> np.ndarray:
    """Bound the charge share, treating nonpositive taper widths as a cliff."""
    income = np.asarray(income)
    width = phase_out_end - phase_out_start
    share = np.divide(
        np.maximum(income - phase_out_start, 0),
        width,
        out=np.asarray(income > phase_out_start, dtype=float),
        where=width > 0,
    )
    return np.clip(share, 0, 1)


def child_benefit_charge_percentage(
    income: np.ndarray, phase_out_start: float, phase_out_end: float
) -> np.ndarray:
    """The appropriate percentage of ITEPA 2003 s. 681C(2), as a fraction.

    One percentage point per hundredth of the phase-out band crossed (per £200
    from 2024-25), capped at 100 and rounded down to a whole number
    (s. 681C(3)(b)). Worked in float64, multiplying before dividing. With
    whole-pound band edges, an income on an exact step (exact in float32 too,
    below £16.7m) gives an integer-valued quotient, which IEEE division returns
    exactly, so no slack is added: slack would round a penny income just
    below a step up to it. A nonpositive band width is a cliff (100 points
    above the start).
    """
    income = np.asarray(income, dtype=np.float64)
    width = float(phase_out_end) - float(phase_out_start)
    excess = np.maximum(income - float(phase_out_start), 0)
    if width > 0:
        points = np.minimum(excess * 100 / width, 100)
    else:
        points = np.where(income > float(phase_out_start), 100.0, 0.0)
    return np.floor(points) / 100


def round_down_to_pounds(amount: np.ndarray) -> np.ndarray:
    """ITEPA 2003 s. 681C(3)(a): amounts not a whole number of pounds are
    rounded down. The amount is first taken to the nearest penny in float64,
    so that £4,199 stored as 4,198.9995 is not rounded down to £4,198, then
    to whole pounds by integer division of the pence. Child Benefit totals and
    charges are whole pence (weekly rates in pence, and whole percentage
    points of whole pounds), so the penny step loses nothing."""
    pence = np.round(np.asarray(amount, dtype=np.float64) * 100)
    return np.floor_divide(pence, 100)

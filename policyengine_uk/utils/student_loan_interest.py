"""Student loan interest rates, averaged over the tax year.

The rate follows the academic year, 1 September to 31 August (SI 2009/470 reg.
3), and its caps can change each month. A tax year spans two academic years, so
each rate here is the mean of the rates for the twelve months from April to
March.
"""

from policyengine_core.model_api import max_, min_, where


def average_over_tax_year(monthly_rate, period):
    """The mean of ``monthly_rate(date)`` over the tax year's twelve months.

    The dates are the 6th of each month from April to March. They stay inside
    the tax year, and after the 1st, when a new rate or cap starts.
    """
    year = period.start.year
    dates = [f"{year}-{month:02d}-06" for month in range(4, 13)]
    dates += [f"{year + 1}-{month:02d}-06" for month in range(1, 4)]
    return sum(monthly_rate(date) for date in dates) / len(dates)


def standard_interest_rate(gov, date):
    """The standard interest rate on ``date`` (SI 2009/470 reg. 3).

    The rise in RPI between the two Marches before the academic year starts, or
    zero if RPI fell. ``gov`` is the parameter tree, not its values on one day.
    Before ONS publishes a March figure, RPI growth for the calendar year that
    the March falls in stands in for it.
    """
    growth = gov.hmrc.student_loans.interest_rates.rpi_to_march(date)
    if growth is None:
        year, month = int(date[:4]), int(date[5:7])
        march_year = year if month >= 9 else year - 1
        growth = gov.economic_assumptions.yoy_growth.obr.rpi(f"{march_year}-01-01")
    return max_(0, growth)


def apply_market_rate_cap(rate, gov, date):
    """``rate`` on ``date`` after the cap that follows market rates.

    SI 2009/470 reg. 20BA(2), from December 2023, caps only a rate at least 0.1
    percentage points above the cap. The earlier reg. 20B capped any higher rate.
    ``rate`` must be in 64 bits: a 32-bit rate can fall on the wrong side.
    """
    p = gov.hmrc.student_loans.interest_rates
    cap = p.market_rate_cap(date)
    # In binary 0.086 - 0.085 comes out just under 0.001. The tolerance is far
    # above that error, and far below the difference that a penny of income makes.
    excess = p.market_rate_cap_trigger(date) - 1e-12
    return where(rate - cap >= excess, min_(rate, cap), rate)

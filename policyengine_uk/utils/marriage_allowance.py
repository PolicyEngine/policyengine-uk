"""The rate test for the Marriage Allowance (ITA 2007 s. 55B(2)(b) and (ba)).

The test reads the income the reliefs and allowances leave in each component,
so it depends on how s. 25(2) shares them. ``income_tax_allocation`` applies
it to each share it compares and, for
``meets_marriage_allowance_income_conditions``, to the share the model
settles on.

Section 55B(2)(ba) asks a second question of a person who pays the dividend nil
rate: would they pay the dividend upper or additional rate "if section 13A
(dividend nil rate) were omitted". Only s. 13A is omitted, so s. 25(2) still sets
the reliefs and allowances in the way that gives the least tax, which can be
another share. ``income_tax_allocation`` answers it, and this module takes the
answer as the dividends the person can have where the income the model holds
passes the basic rate limit: the dividend allowance where they would not pay
those rates, and none where they would. Where the income entered does not pass
the limit, and only float32 rounding carries the income held past it, the answer
is all their dividends.
"""

from types import SimpleNamespace

import numpy as np


def marriage_allowance_rate_limits(person, period, income_tax):
    """The limits the rate test applies for the tax year.

    Parliament extends the rate limits by the grossed-up Gift Aid gift
    (s. 414(2)(b)); the gift does not reduce taxable income. Before 2017-18
    this test uses the basic rate limit for Scottish taxpayers, as their
    liability does.
    """
    rates = income_tax.rates
    # In float64, so a limit raised by a gift keeps the gift's pence.
    gross_gift = np.asarray(person("gift_aid_grossed_up", period), dtype=np.float64)
    # The Scottish higher rate follows the starter, basic and intermediate
    # rates; in 2017-18 the Scottish scale had only the basic rate below it.
    # Before 2017-18 the test holds a Scottish taxpayer to the basic rate
    # limit. The Scottish rates of s. 11A start in 2016-17 (FA 2014 Sch. 38
    # para. 12, SI 2015/2000 art. 3). That year Parliament charged the Scottish
    # basic rate on income that would otherwise bear the basic rate
    # (s. 11A(1)). The model reads its Scottish scale's 2017-18 values in
    # earlier years too, so the test sets the limit by the year.
    scottish = rates.scotland.rates
    basic_rate_limit = rates.uk.thresholds[1] + gross_gift
    if period.start.year < 2017 or len(scottish.rates) < 3:
        scottish_limit = basic_rate_limit
    elif len(scottish.rates) == 3:
        scottish_limit = scottish.thresholds[1] + gross_gift
    else:
        scottish_limit = scottish.thresholds[3] + gross_gift
    non_savings_limit = np.where(
        person("pays_scottish_income_tax", period),
        scottish_limit,
        basic_rate_limit,
    )
    # Parliament gave the savings nil rate effect from 2016-17 (FA 2016
    # s. 4(17)).
    if period.start.year < 2016:
        savings_allowance = 0
    else:
        savings_allowance = person("savings_allowance", period)
    # Parliament gave the dividend nil rate and s. 55B(2)(ba) effect from
    # 2016-17 too (FA 2016 s. 5).
    if period.start.year < 2016:
        dividend_allowance = 0
    else:
        dividend_allowance = income_tax.allowances.dividend_allowance
    return SimpleNamespace(
        non_savings=non_savings_limit,
        basic_rate=basic_rate_limit,
        starting=rates.savings_starter_rate.allowance,
        savings_allowance=savings_allowance,
        dividend_allowance=dividend_allowance,
    )


def meets_marriage_allowance_rate_test(
    non_savings, savings, dividends, limits, nil_rate_dividends=0
):
    """Whether non-savings income, savings and dividends left after the
    deductions bear only the rates Parliament permits (s. 55B(2)(b) and (ba)),
    against ``marriage_allowance_rate_limits``.

    ``nil_rate_dividends`` is the most dividends the person can have where they
    pass the basic rate limit: the dividend allowance for a person who would pay
    no dividend upper or additional rate without s. 13A, all their dividends for
    a person whose income entered is within the limit, and nil, the default, for
    anyone else."""
    # Savings sit above non-savings income (s. 16) and take the rest-of-UK
    # limits (s. 11D(6)). Up to the basic rate limit they bear a basic rate or
    # the starting rate for savings, both permitted: Parliament charges the
    # starting rate only on savings that would otherwise bear a basic rate
    # (s. 12(1), and s. 12(1)(b) from 2017-18). Above the limit it permits only
    # the savings nil rate (s. 55B(2)(b)), which it charges on the lowest
    # savings above the starting rate limit for savings, up to the savings
    # allowance (s. 12A(1) to (4)); dividends sit above savings (s. 16) and
    # don't move this slice. The person fails the test if any savings above the
    # basic rate limit lie outside the slice.
    below_dividends = non_savings + savings
    nil_rate_start = np.maximum(non_savings, limits.starting)
    nil_rate_top = np.minimum(
        below_dividends, nil_rate_start + limits.savings_allowance
    )
    savings_above_basic = np.maximum(
        0, below_dividends - np.maximum(non_savings, limits.basic_rate)
    )
    nil_rate_above_basic = np.maximum(
        0, nil_rate_top - np.maximum(nil_rate_start, limits.basic_rate)
    )
    savings_at_forbidden_rates = savings_above_basic - nil_rate_above_basic > 0
    # Dividends form the top slice, above all non-savings income and savings
    # (s. 16). Parliament charges the dividend upper rate on dividends that would
    # otherwise bear the higher rate (s. 13(2)), and the higher rate starts at
    # the basic rate limit plus the gross gift (ss. 10(3) and 414(2)(b)). The
    # dividend nil rate covers the lowest dividends (s. 13A(2)), so dividends
    # that pass the limit bear only that rate where they fit the dividend
    # allowance. A person who would bear the upper rate without s. 13A fails
    # with any dividends above the limit (s. 55B(2)(ba)). One with no dividends
    # left pays no dividend nil rate, so (ba) does not apply to them.
    dividends_above_basic = (dividends > nil_rate_dividends) & (
        below_dividends + dividends > limits.basic_rate
    )
    return (
        (non_savings <= limits.non_savings)
        & ~savings_at_forbidden_rates
        & ~dividends_above_basic
    )

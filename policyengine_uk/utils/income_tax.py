from types import SimpleNamespace

import numpy as np


def net_income_from_adjusted_net_income(person, period, adjusted_net_income):
    """Restore the model's pre-allowance base from supplied s.58 ANI."""
    return (
        adjusted_net_income
        + person("gift_aid_grossed_up", period)
        + person("pension_contributions_relief", period)
    )


def earned_income_band_amount(person, period, parameters, band):
    """Return taxable earnings between the applicable Gift Aid-adjusted limits."""
    rates = parameters(period).gov.hmrc.income_tax.rates
    income = person("earned_taxable_income", period)
    gift = person("gift_aid_grossed_up", period)
    uk_amount = _band_amount(
        rates.uk, income, gift, band, 1, 3, merge_equal_upper=band == 2
    )
    if period.start.year < 2017:
        return uk_amount

    scottish, position, first_extended = _scottish_earned_income_band(
        parameters, period, band
    )
    scottish_amount = (
        0
        if position is None
        else _band_amount(
            scottish, income, gift, position, first_extended, len(scottish.thresholds)
        )
    )
    return np.where(
        person("pays_scottish_income_tax", period), scottish_amount, uk_amount
    )


def earned_income_band_rate(person, period, parameters, band):
    """Return the rate that applies to the named earned income band."""
    uk_rate = parameters(period).gov.hmrc.income_tax.rates.uk.rates[band]
    if period.start.year < 2017:
        return uk_rate

    scottish, position, _ = _scottish_earned_income_band(parameters, period, band)
    scottish_rate = 0 if position is None else scottish.rates[position]
    return np.where(person("pays_scottish_income_tax", period), scottish_rate, uk_rate)


def _scottish_earned_income_band(parameters, period, band):
    # The original brackets retain their names when Core's marginal scale
    # combines coincident thresholds. Bracket 4 is the top band before the
    # advanced rate begins in 2024-25. Gift Aid extends limits above basic.
    brackets = parameters.gov.hmrc.income_tax.rates.scotland.rates.brackets
    named_index = (1, 3, 4 if period.start.year < 2024 else 5)[band]
    positions, thresholds, rates = {}, [], []
    for index, bracket in enumerate(brackets):
        values = bracket(period.start)
        threshold = getattr(values, "threshold", None)
        rate = getattr(values, "rate", None)
        if threshold is not None and rate is not None:
            positions[index] = len(thresholds)
            thresholds.append(threshold)
            rates.append(rate * getattr(values, "base", 1.0))
    return (
        SimpleNamespace(thresholds=thresholds, rates=rates),
        positions.get(named_index),
        sum(index < 2 for index in positions),
    )


def _band_amount(
    scale, income, gift, band, first_extended, end_extended, merge_equal_upper=False
):
    thresholds = scale.thresholds
    lower = thresholds[band]
    if first_extended <= band < end_extended:
        lower = lower + gift

    next_band = band + 1
    if merge_equal_upper:
        # An optional UK bracket at the additional rate continues that band.
        while (
            next_band < len(thresholds) and scale.rates[next_band] == scale.rates[band]
        ):
            next_band += 1
    if next_band == len(thresholds):
        return np.maximum(0, income - lower)

    upper = thresholds[next_band]
    if first_extended <= next_band < end_extended:
        upper = upper + gift
    return np.maximum(0, np.minimum(income, upper) - lower)


def calc_income_tax_with_gift_aid(
    scale, income, gross_gift, first_extended_threshold=1, last_extended_threshold=3
):
    """Apply ITA 2007 s.414(2)(b) to a per-person marginal-rate schedule.

    Moving a threshold t to t + G removes the rate step on the overlap
    with [t, t + G]. Summing those steps remains exact even when a gift
    spans several bands. Starting at index 2 leaves the Scottish starter
    band's upper limit unchanged. The default stop extends only the UK
    basic and higher limits, excluding the model's optional extra bracket.
    Scottish callers extend all subsequent limits. The scale is never mutated.
    https://www.legislation.gov.uk/ukpga/2007/3/section/414
    """
    tax = scale.calc(income)
    for index in range(
        first_extended_threshold, min(last_extended_threshold, len(scale.thresholds))
    ):
        overlap = np.clip(income - scale.thresholds[index], 0, gross_gift)
        tax = tax - (scale.rates[index] - scale.rates[index - 1]) * overlap
    return tax


def first_extended_scottish_threshold(scale):
    # The three-rate schedule before 2018 has no starter rate. Later
    # schedules have starter, basic, intermediate and higher rates.
    return 1 if len(scale.thresholds) == 3 else 2

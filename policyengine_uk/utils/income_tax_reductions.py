"""Step 6 of the Income Tax calculation (ITA 2007 s. 23): tax reductions."""

import numpy as np

from policyengine_uk.utils.income_tax import income_in_band


def earlier_tax_reductions(income_tax, name: str) -> list:
    """The tax reductions listed before ``name`` in step_6_tax_reductions.

    ITA 2007 s. 29(2)-(3) allows each reduction only so far as there is Step 5
    tax left after the reductions already deducted. The order does not change
    their total, so the model deducts them in list order: each capped reduction
    takes the tax the ones before it leave. A reduction not in the list (a
    reform has removed it) comes after every listed one.
    """
    subtractions = list(income_tax.step_6_tax_reductions)
    if name in subtractions:
        return subtractions[: subtractions.index(name)]
    return subtractions


def deficiency_rate_bands(
    income_tax,
    year,
    scottish,
    gift,
    earned,
    property_start,
    property_income,
    savings_higher,
    savings_end,
    dividends,
):
    """Return the eligible income slices in the attribution order of s. 539."""
    rates = income_tax.rates
    uk_lower, uk_upper = (t + gift for t in rates.uk.thresholds[1:3])
    property_end = property_start + property_income
    uk_pay = income_in_band(0, earned, uk_lower, uk_upper)
    uk_property = income_in_band(property_start, property_end, uk_lower, uk_upper)
    if year < 2027:
        uk_pay = uk_pay + uk_property

    uk_basic, uk_higher = rates.uk.rates[:2]
    bands = [(uk_higher, uk_higher - uk_basic, np.where(scottish, 0, uk_pay))]
    if year >= 2027:
        higher, basic = rates.property.higher, rates.property.basic
        bands.append((higher, higher - basic, np.where(scottish, 0, uk_property)))

    if year >= 2017:
        scale = rates.scotland.rates
        # The three-band schedule has no starter or intermediate rate.
        basic_index, higher_index = (0, 1) if year == 2017 else (1, 3)
        indices = (higher_index, higher_index + 1) if year >= 2024 else (higher_index,)
        for index in indices:
            lower, upper = (t + gift for t in scale.thresholds[index : index + 2])
            amount = income_in_band(0, earned, lower, upper) + income_in_band(
                property_start, property_end, lower, upper
            )
            rate = scale.rates[index]
            bands.append(
                (rate, rate - scale.rates[basic_index], np.where(scottish, amount, 0))
            )

    higher, basic = rates.savings.higher, rates.savings.basic
    bands.append((higher, higher - basic, savings_higher))
    lower, upper = (t + gift for t in rates.dividends.thresholds[1:3])
    dividend_amount = income_in_band(
        savings_end + income_tax.allowances.dividend_allowance,
        savings_end + dividends,
        lower,
        upper,
    )
    ordinary, upper_rate = rates.dividends.rates[:2]
    dividend_band = (upper_rate, upper_rate - ordinary, dividend_amount)
    if year >= 2024:
        # Section 539(9) puts the largest rate difference first.
        ordered = sorted([*bands, dividend_band], key=lambda band: -band[1])
    else:
        ordered = [dividend_band, *sorted(bands, key=lambda band: -band[0])]
    return [(difference, amount) for _, difference, amount in ordered]


def deficiency_reduction(deficiency, bands):
    """Value the attributed amounts at the differences between rates."""
    total = 0
    for difference, amount in bands:
        attributed = np.minimum(deficiency, amount)
        total = total + attributed * difference
        deficiency = deficiency - attributed
    return total

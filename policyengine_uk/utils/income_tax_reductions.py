"""Step 6 of the Income Tax calculation (ITA 2007 s. 23): tax reductions."""

import numpy as np
from policyengine_core.model_api import max_, min_, where

from policyengine_uk.utils.income_tax import income_in_band


def earlier_tax_reductions(income_tax, name: str) -> list:
    """The tax reductions listed before ``name`` in step_6_tax_reductions.

    ITA 2007 s. 29(2)-(3) allows each reduction only so far as there is Step 5
    tax left after the reductions already deducted. The order does not change
    their total, so the model deducts them in list order, with foreign tax
    credits last under s. 27(6). Each capped reduction takes the tax the ones
    before it leave. A reduction not in the list (a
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
    earnings_end=None,
):
    """Return the eligible income slices in the attribution order of s. 539."""
    rates = income_tax.rates
    uk_lower, uk_upper = (t + gift for t in rates.uk.thresholds[1:3])
    property_end = property_start + property_income
    bands = []

    def add_band(source, amount, rate, lower_rate):
        bands.append((rate, rate - lower_rate, source, amount))

    def add_earned_bands(lower, upper, rate, lower_rate, applies):
        end = earned if earnings_end is None else min_(earned, earnings_end)
        earnings = income_in_band(0, end, lower, upper)
        add_band("earned", where(applies, earnings, 0), rate, lower_rate)
        if earnings_end is not None:
            other = income_in_band(end, earned, lower, upper)
            add_band("other", where(applies, other, 0), rate, lower_rate)

    uk_basic, uk_higher = rates.uk.rates[:2]
    add_earned_bands(uk_lower, uk_upper, uk_higher, uk_basic, ~scottish)
    uk_property = income_in_band(property_start, property_end, uk_lower, uk_upper)
    # Welsh property rates use the UK property schedule in the model.
    property_higher = rates.property.higher if year >= 2027 else uk_higher
    property_basic = rates.property.basic if year >= 2027 else uk_basic
    add_band(
        "property", where(scottish, 0, uk_property), property_higher, property_basic
    )

    if year >= 2017:
        # Scottish property uses the same schedule as other Scottish income.
        scale = rates.scotland.rates
        # The three-band schedule has no starter or intermediate rate.
        basic_index, higher_index = (0, 1) if year == 2017 else (1, 3)
        indices = (higher_index, higher_index + 1) if year >= 2024 else (higher_index,)
        for index in indices:
            lower, upper = (t + gift for t in scale.thresholds[index : index + 2])
            rate, basic = scale.rates[index], scale.rates[basic_index]
            add_earned_bands(lower, upper, rate, basic, scottish)
            amount = income_in_band(property_start, property_end, lower, upper)
            add_band("property", where(scottish, amount, 0), rate, basic)

    add_band("savings", savings_higher, rates.savings.higher, rates.savings.basic)
    lower, upper = (t + gift for t in rates.dividends.thresholds[1:3])
    dividend_amount = income_in_band(
        savings_end + income_tax.allowances.dividend_allowance,
        savings_end + dividends,
        lower,
        upper,
    )
    ordinary, upper_rate = rates.dividends.rates[:2]
    dividend_band = (upper_rate, upper_rate - ordinary, "dividends", dividend_amount)
    if year >= 2024:
        # Section 539(9) puts the largest rate difference first.
        ordered = sorted([*bands, dividend_band], key=lambda band: -band[1])
    else:
        ordered = [dividend_band, *sorted(bands, key=lambda band: -band[0])]
    return [(source, difference, amount) for _, difference, source, amount in ordered]


def deficiency_reductions(deficiency, bands, tax_left=np.inf):
    """Value the attributed amounts by source, up to the available tax."""
    by_source = {}
    for source, difference, amount in bands:
        attributed = min_(deficiency, amount)
        reduction = min_(tax_left, attributed * difference)
        by_source[source] = by_source.get(source, 0) + reduction
        deficiency = deficiency - attributed
        tax_left = tax_left - reduction
    return by_source


def person_deficiency_bands(person, period, income_tax, earnings_end=None):
    """The eligible slices at the person's actual allowance allocation."""
    year = period.start.year
    property_income = person("taxable_property_income_after_allowances", period)
    property_start = max_(
        0, person("non_savings_income_after_allowances", period) - property_income
    )
    savings = max_(
        0,
        person("taxable_savings_interest_income", period)
        - person("received_allowances_savings_income", period),
    )
    dividends = max_(
        0,
        person("taxable_dividend_income", period)
        - person("received_allowances_dividend_income", period),
    )
    return deficiency_rate_bands(
        income_tax,
        year,
        person("pays_scottish_income_tax", period) & (year >= 2017),
        person("gift_aid_grossed_up", period),
        person("earned_taxable_income", period),
        property_start,
        property_income,
        person("higher_rate_savings_income", period),
        person("non_savings_taxable_income", period) + savings,
        dividends,
        earnings_end,
    )


def applied_deficiency_by_source(
    person, period, income_tax, applied, earnings_end=None
):
    """Attribute the applied reduction to the sources that generated it."""
    if not np.any(applied > 0):
        return {}
    deficiency = max_(0, person("deficiency_relief", period))
    if not np.any(deficiency > 0):
        return {}
    bands = person_deficiency_bands(person, period, income_tax, earnings_end)
    return deficiency_reductions(deficiency, bands, max_(0, applied))

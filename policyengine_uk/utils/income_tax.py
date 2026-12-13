import numpy as np


def net_income_from_adjusted_net_income(person, period, adjusted_net_income):
    """Restore the model's pre-allowance base from supplied s.58 ANI."""
    return (
        adjusted_net_income
        + person("gift_aid_grossed_up", period)
        + person("pension_contributions_relief", period)
    )


def calc_income_tax_with_gift_aid(
    scale, income, gross_gift, first_extended_threshold=1, last_extended_threshold=3
):
    """Apply ITA 2007 s.414(2)(b) to a per-person marginal-rate schedule.

    Moving a threshold t to t + G removes the rate step on the overlap
    with [t, t + G]. Summing those steps remains exact even when a gift
    spans several bands. Starting at index 2 leaves the Scottish starter
    band's upper limit unchanged. The default stop extends only the UK
    basic and higher limits, excluding the model's optional extra bracket.
    Scottish callers extend all subsequent limits. Pass None for gross_gift
    to apply the scale without extensions. The scale is never mutated.
    https://www.legislation.gov.uk/ukpga/2007/3/section/414
    """
    tax = scale.calc(income)
    if gross_gift is None:
        return tax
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


def taxable_savings_income_in_band(
    person,
    period,
    income_tax,
    band_lower: np.ndarray | float,
    band_upper: np.ndarray | float,
) -> np.ndarray:
    """Allocate savings after the union of starting-rate and nil-rate slices.

    ITA 2007 s.12A places the savings nil rate above the starting-rate limit.
    For custom phase-out reforms, stack the nil slice after the actual
    starting-rate slice as well, preserving the full savings allowance.
    This stacking is a model convention for hypothetical reforms; s.12
    does not specify a phase-out. A higher reformed limit can still leave
    a taxable gap, and each relief is subtracted only once.
    https://www.legislation.gov.uk/ukpga/2007/3/section/12
    https://www.legislation.gov.uk/ukpga/2007/3/section/12A
    https://www.legislation.gov.uk/ukpga/2007/3/section/16
    """
    other_income = person("non_savings_taxable_income", period)
    savings_income = np.maximum(
        0,
        person("taxable_savings_interest_income", period)
        - person("received_allowances_savings_income", period),
    )
    savings_end = other_income + savings_income
    band_start = np.maximum(other_income, band_lower)
    band_end = np.minimum(savings_end, band_upper)
    starting_end = other_income + person("savings_starter_rate_income", period)
    starting_in_band = np.maximum(0, np.minimum(band_end, starting_end) - band_start)
    nil_start = np.maximum(
        np.maximum(other_income, income_tax.rates.savings_starter_rate.allowance),
        starting_end,
    )
    nil_end = np.minimum(savings_end, nil_start + person("savings_allowance", period))
    nil_in_band = np.maximum(
        0,
        np.minimum(band_end, nil_end)
        - np.maximum(band_start, np.maximum(nil_start, starting_end)),
    )
    return np.maximum(
        0, np.maximum(0, band_end - band_start) - starting_in_band - nil_in_band
    )


def scottish_property_tax_scale(scotland):
    """From 2027-28, apply property rate additions on the main Scottish limits."""
    scale = scotland.rates
    p = scotland.property_rate_addition
    additions = (p.starter, p.basic, p.intermediate, p.higher, p.advanced, p.top)
    if not any(additions):
        return scale
    property_scale = scale.copy()
    property_scale.rates = [
        rate + addition for rate, addition in zip(scale.rates, additions, strict=True)
    ]
    return property_scale


def uses_welsh_income_tax(person, period):
    """Apply the annual Welsh declaration from the first Welsh tax year.

    An explicit Scottish counterfactual takes precedence over a Welsh
    declaration, including a conflicting pair of supplied declarations.
    """
    if period.start.year < 2019:
        return person.filled_array(False)
    return person("pays_welsh_income_tax", period) & ~person(
        "pays_scottish_income_tax", period
    )


def welsh_income_tax_scale(rates):
    """Welsh main rates on reserved UK limits, without mutating the UK scale.

    ITA 2007 ss. 6B and 11B reduce each UK rate by the statutory amount
    and add the corresponding Welsh component. The additional component
    also applies to the model's optional additional-rate tail.
    """
    wales = rates.wales
    adjustments = (
        wales.basic - wales.uk_rate_reduction,
        wales.higher - wales.uk_rate_reduction,
        wales.additional - wales.uk_rate_reduction,
    )
    if not any(adjustments):
        return rates.uk
    scale = rates.uk.copy()
    scale.rates = [
        rate + adjustments[min(index, 2)] for index, rate in enumerate(rates.uk.rates)
    ]
    return scale


def calc_main_income_tax(person, period, rates, income, gross_gift=None):
    """Tax at the person's main rates, extending limits only when given Gift Aid."""
    scottish = rates.scotland.rates
    welsh = welsh_income_tax_scale(rates)
    non_scottish_tax = calc_income_tax_with_gift_aid(rates.uk, income, gross_gift)
    if welsh is not rates.uk:
        non_scottish_tax = np.where(
            uses_welsh_income_tax(person, period),
            calc_income_tax_with_gift_aid(welsh, income, gross_gift),
            non_scottish_tax,
        )
    return np.where(
        person("pays_scottish_income_tax", period),
        calc_income_tax_with_gift_aid(
            scottish,
            income,
            gross_gift,
            first_extended_scottish_threshold(scottish),
            len(scottish.thresholds),
        ),
        non_scottish_tax,
    )

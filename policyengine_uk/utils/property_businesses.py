"""Separate property businesses under ITTOIA s.268 and ITA s.118."""

import numpy as np

from policyengine_uk.utils.single_precision import exact_amount


def positive_profits(person, period, *, include_room=True):
    """Profits before residential finance costs and the property allowance."""
    overseas = exact_amount(person("overseas_property_income", period))
    uk = exact_amount(person("property_income", period)) - overseas
    if include_room:
        uk += exact_amount(person("taxable_rent_a_room_income", period))
    # Taking the overseas part off and adding it back leaves tiny fractions,
    # which would put gross receipts of the same amount below the profits.
    return np.round(np.maximum(uk, 0) + np.maximum(overseas, 0), 6)


def known_receipts(person, period, profit):
    """Whether the receipts entered cover the profits, apart from rounding.

    Allows two pence, or two float32 steps of the largest amount entered: a
    small UK profit is the difference between the total and the loss abroad.
    """
    receipts = person("property_rental_income", period)
    largest = np.abs(receipts)
    for name in ("property_income", "overseas_property_income"):
        largest = np.maximum(largest, np.abs(person(name, period)))
    with np.errstate(under="ignore", over="ignore", invalid="ignore"):
        margin = np.maximum(0.02, 2 * np.spacing(largest).astype(np.float64))
    return (receipts > 0) & (exact_amount(receipts) + margin >= profit)


def separate_profits(person, period):
    # Section 272A restricts costs of the business with the loan. With only
    # one cost input, assume costs in proportion to positive profits. This
    # gives the same total as deducting once after flooring both businesses.
    costs = exact_amount(person("deductible_property_finance_costs", period))
    return np.maximum(positive_profits(person, period) - costs, 0)

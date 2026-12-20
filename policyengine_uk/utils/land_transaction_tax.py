"""Band arithmetic shared by household and firm land transaction taxes.

Stamp Duty Land Tax on non-residential purchases was charged until 16 March
2016 at one percentage of the whole price: the rate for the band the price
falls in. From 17 March 2016 each band's rate is charged on the slice of the
price in that band. ``gov.hmrc.stamp_duty.non_residential.
purchase_charged_on_whole_price`` switches between the two.
"""

import numpy as np
from policyengine_core.model_api import ArrayLike, max_, where


def whole_price_tax(scale, price: ArrayLike) -> np.ndarray:
    """The whole price at the rate for the band it falls in: the highest band
    whose threshold the price exceeds, or no band, and so no tax, when the
    price exceeds no threshold."""
    thresholds = np.array(scale.thresholds, dtype=float)
    rates = np.array(scale.rates, dtype=float)
    # Each band covers prices that exceed its threshold and do not exceed
    # the next one.
    exceeds = np.asarray(price, dtype=float)[:, None] > thresholds[None, :]
    band = exceeds.sum(axis=1) - 1
    whole_price_rate = where(band >= 0, rates[max_(band, 0)], 0)
    return whole_price_rate * price


def purchase_tax(scale, price: ArrayLike, charged_on_whole_price) -> np.ndarray:
    """Tax on ``price`` under ``scale``: the whole-price charge when
    ``charged_on_whole_price`` holds, otherwise each band's rate on its
    slice."""
    return where(
        charged_on_whole_price,
        whole_price_tax(scale, price),
        scale.calc(price),
    )


def slice_tax_without_nil_band(scale, price: ArrayLike) -> np.ndarray:
    """Tax on ``price`` by slice under ``scale`` with its first (nil) band
    treated as part of the next band: the slice of the price in the first
    band is charged at the second band's rate. A scale with fewer than two
    bands, such as one before its first stated date, has no next band and
    is charged as it stands."""
    thresholds = np.array(scale.thresholds, dtype=float)
    rates = np.array(scale.rates, dtype=float)
    price = np.asarray(price, dtype=float)
    if len(thresholds) < 2:
        return scale.calc(price)
    first_band_slice = np.clip(price - thresholds[0], 0, thresholds[1] - thresholds[0])
    return scale.calc(price) + (rates[1] - rates[0]) * first_band_slice


def firm_transaction_tax(
    firm,
    period,
    purchase,
    rent_scale,
    premium_scale=None,
    premium_nil_band_rent_limit=None,
) -> np.ndarray:
    """A firm's tax on its non-residential land transactions in the year.

    The bands apply to each transaction, and a firm record holds only the
    year's totals and the number of transactions, so the totals are split
    equally between them: tax = n x tax(total / n). ``purchase`` maps the
    consideration other than rent (prices and lease premiums) to tax, and
    ``rent_scale`` is the scale on the net present value of lease rent. The
    two are charged separately and added. Negative inputs count as 0.

    Where a nation takes the nil band away from a lease premium once the
    relevant rent reaches a limit, ``premium_nil_band_rent_limit`` is that
    limit and ``premium_scale`` the scale ``purchase`` charges by slice. When
    the relevant rent per transaction (``firm_non_residential_lease_annual_rent``
    over n) is at least the limit, the consideration per transaction is
    charged on ``premium_scale`` with its nil band treated as part of the next
    band. Left as None, as for Stamp Duty Land Tax, the rent does not affect
    the tax on the consideration.
    """
    n = max_(firm("firm_n_non_residential_purchases", period), 1)
    consideration = max_(firm("firm_non_residential_consideration", period), 0)
    lease_npv = max_(firm("firm_non_residential_lease_npv", period), 0)
    consideration_per_transaction = consideration / n
    consideration_tax = purchase(consideration_per_transaction)
    if premium_nil_band_rent_limit is not None:
        relevant_rent = max_(firm("firm_non_residential_lease_annual_rent", period), 0)
        nil_band_removed = relevant_rent / n >= premium_nil_band_rent_limit
        consideration_tax = where(
            nil_band_removed,
            slice_tax_without_nil_band(premium_scale, consideration_per_transaction),
            consideration_tax,
        )
    return n * (consideration_tax + rent_scale.calc(lease_npv / n))


def firm_dwelling_transaction_tax(firm, period, purchase, flat_rate=0) -> np.ndarray:
    """A firm's tax on the dwellings it buys in the year.

    As in ``firm_transaction_tax``, the year's total is split equally between
    the purchases: tax = n x tax(total / n), where ``purchase`` maps the
    consideration for one purchase to tax. ``flat_rate`` is charged on the
    whole of ``firm_residential_flat_rate_consideration``; only Stamp Duty
    Land Tax has one. Negative inputs count as 0.

    A sole trader is an individual, taxed under other tests and through the
    household inputs, so it pays 0 here. Every other legal form is charged.
    """
    n = max_(firm("firm_n_residential_purchases", period), 1)
    consideration = max_(firm("firm_residential_consideration", period), 0)
    flat_rate_consideration = max_(
        firm("firm_residential_flat_rate_consideration", period), 0
    )
    legal_form = firm("firm_legal_form", period)
    is_sole_trader = legal_form == legal_form.possible_values.SOLE_TRADER
    tax = n * purchase(consideration / n) + flat_rate * flat_rate_consideration
    return where(is_sole_trader, 0, tax)

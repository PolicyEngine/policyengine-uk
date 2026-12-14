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


def firm_transaction_tax(firm, period, purchase, rent_scale) -> np.ndarray:
    """A firm's tax on its non-residential land transactions in the year.

    The bands apply to each transaction, and a firm record holds only the
    year's totals and the number of transactions, so the totals are split
    equally between them: tax = n x tax(total / n). ``purchase`` maps the
    consideration other than rent (prices and lease premiums) to tax, and
    ``rent_scale`` is the scale on the net present value of lease rent. The
    two are charged separately and added. Negative inputs count as 0.
    """
    n = max_(firm("firm_n_non_residential_purchases", period), 1)
    consideration = max_(firm("firm_non_residential_consideration", period), 0)
    lease_npv = max_(firm("firm_non_residential_lease_npv", period), 0)
    return n * (purchase(consideration / n) + rent_scale.calc(lease_npv / n))

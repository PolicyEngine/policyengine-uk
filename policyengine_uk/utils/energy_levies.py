"""Shared pieces of the energy bill levies borne by firms.

The levies are charged on the electricity a licensed supplier sells the firm
(firm_electricity_kwh), in megawatt hours, less the shares excluded for
energy-intensive users where the exemption applies to that levy.
"""

from datetime import date
from decimal import Decimal

from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import round_half_up, written_decimal

KWH_PER_MWH = 1_000


def in_northern_ireland(firm, period):
    region = firm("firm_region", period)
    return region == region.possible_values.NORTHERN_IRELAND


def in_scotland(firm, period):
    region = firm("firm_region", period)
    return region == region.possible_values.SCOTLAND


def certificate_hundredths(share, proportion=1):
    """``share`` times ``proportion`` in whole hundredths, as an EII
    certificate states it: to the nearest hundredth with 0.005 rounded upwards
    (SI 2015/721 reg. 11(1)(a)). The product is exact, on the decimal the share
    was written as, so nothing below a half-hundredth is rounded up."""
    proportion = Decimal(str(float(proportion)))
    return round_half_up(written_decimal(share) * proportion * 100)


def bics_tier(relevant, remainder_hundredths, bics):
    """The BICS tier (SI 2026/1171 reg. 8(2)) of a firm whose relevant
    electricity is the share ``relevant`` of all its electricity, tested
    against the ``remainder_hundredths`` not on an EII certificate. ``bics``
    holds the thresholds and exemptions. The relevant share is compared with
    the threshold times the remainder, so nothing is divided or rounded."""
    relevant_hundredths = written_decimal(relevant) * 100

    def threshold(share):
        return Decimal(str(float(share))) * remainder_hundredths

    return where(
        relevant_hundredths >= threshold(bics.upper_threshold),
        bics.full_exemption,
        where(
            relevant_hundredths > threshold(bics.lower_threshold),
            bics.partial_exemption,
            0,
        ),
    )


def whole_certificates(kwh, level):
    """Renewables Obligation Certificates for ``kwh`` at ``level`` certificates
    per megawatt hour, to the nearest whole number with one-half rounded
    upwards (Renewables Obligation Order 2015 art. 7(4)). The product is exact,
    on the kilowatt hours as written."""
    mwh = written_decimal(kwh) / KWH_PER_MWH
    return round_half_up(mwh * Decimal(str(float(level)))).astype(np.float64)


def electricity_mwh(firm, period, variable="firm_electricity_kwh"):
    """``variable`` in megawatt hours, with negative values counted as 0."""
    return max_(firm(variable, period), 0) / KWH_PER_MWH


def supplied_mwh_after_eii(firm, period):
    """Megawatt hours a licensed supplier sold less EII excluded electricity
    only: BICS excluded electricity stays in."""
    return electricity_mwh(
        firm, period, "firm_electricity_supplied_to_customers_kwh"
    ) + electricity_mwh(firm, period, "firm_bics_excluded_electricity_supplied_kwh")


def chargeable_mwh(firm, period, eii_applies, bics_applies=False):
    """The firm's electricity in megawatt hours less the shares excluded from
    a Great Britain levy: the EII exempt share where ``eii_applies``, and the
    BICS exempt share where ``bics_applies`` (a scalar or a firm array). Both
    shares are 0 in Northern Ireland."""
    eii = firm("firm_eii_exempt_electricity_share", period)
    bics = firm("firm_bics_exempt_electricity_share", period)
    excluded = eii * eii_applies + bics * bics_applies
    return electricity_mwh(firm, period) * max_(1 - excluded, 0)


def days_in_levy_year(period, first_day):
    """Days charged in the levy year that starts on 1 April of the model year:
    366 when the following February has 29 days, only those from ``first_day``
    (year, month and day) in the year the levy starts, and none before it."""
    start = date(period.start.year, 4, 1)
    end = date(period.start.year + 1, 4, 1)
    return max((end - max(start, date(*first_day))).days, 0)

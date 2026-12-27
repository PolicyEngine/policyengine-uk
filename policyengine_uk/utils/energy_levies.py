"""Shared pieces of the energy bill levies borne by firms.

The levies are charged on the electricity a licensed supplier sells the firm
(firm_electricity_kwh), in megawatt hours, less the shares excluded for
energy-intensive users where the exemption applies to that levy.
"""

from policyengine_uk.model_api import *

KWH_PER_MWH = 1_000


def in_northern_ireland(firm, period):
    region = firm("firm_region", period)
    return region == region.possible_values.NORTHERN_IRELAND


def in_scotland(firm, period):
    region = firm("firm_region", period)
    return region == region.possible_values.SCOTLAND


def nearest_hundredth(share):
    """``share`` rounded to the nearest hundredth, halves upwards, as an EII
    certificate states it (SI 2015/721 reg. 11(1)(a)). The small tolerance is
    larger than single-precision error, so an exact half always rounds up."""
    hundredths = np.asarray(share, dtype=np.float64) * 100
    return np.floor(hundredths + 0.5 + 1e-4) / 100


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


def days_in_levy_year(period):
    """Days in the levy year that starts on 1 April of the model year: 366
    when the following February has 29 days."""
    start = period.start.year
    return (
        np.datetime64(f"{start + 1}-04-01") - np.datetime64(f"{start}-04-01")
    ).astype(int)

from typing import NamedTuple

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

FLAT_SHARE = "state_pension_flat_share"
ADDON_WEEKLY_BASE = "state_pension_addon_weekly_base"
FLOAT32 = np.finfo(np.float32)


class StatePensionSplit(NamedTuple):
    data_year: int
    pension_type: np.ndarray
    reported: np.ndarray
    flat_share: np.ndarray
    addon_weekly: np.ndarray

    def flat_amount(self, rate, pension_type):
        """Pay the period's full rate in proportion to the flat share."""
        weekly = np.where(self.pension_type == pension_type, self.flat_share * rate, 0)
        return weekly * WEEKS_IN_YEAR

    def additional_amount(self, person, period, parameters):
        """Uprate the add-on by September CPI from the data year."""
        september_cpi = (
            parameters.gov.economic_assumptions.indices.september_cpi_uprating
        )
        uprating = september_cpi(period) / september_cpi(self.data_year)
        eligible = person("is_SP_age", period) & (
            self.pension_type != self.pension_type.possible_values.NONE
        )
        return eligible * self.addon_weekly * uprating * WEEKS_IN_YEAR


def current_law_state_pension(parameters, year):
    """Current-law State Pension parameters for a year (#2122).

    Reads ``parameters.baseline``, the copy of the parameters without
    reforms, at 30 April, the date the fiscal-year conversion samples. The
    copy is there while a reformed simulation is built, before its
    current-law baseline simulation is attached.
    """
    return parameters(f"{year}-04-30").baseline.gov.dwp.state_pension


def _legislated_cap(person, data_year, pension_type, parameters):
    """Read the rates at which the data-year amount was reported (#2122)."""
    legislated = current_law_state_pension(parameters, data_year)
    types = pension_type.possible_values
    return np.select(
        [pension_type == types.BASIC, pension_type == types.NEW],
        [
            legislated.basic_state_pension.amount,
            legislated.new_state_pension.amount,
        ],
        default=0,
    )


def state_pension_cap_split(person, period, parameters, *, data_year_type=False):
    """Split the data-year report at the cap for the chosen pension type."""
    data_year = state_pension_data_year(person, period)
    pension_type = person("state_pension_type", data_year if data_year_type else period)
    reported = person("state_pension_reported_excluding_age_addition", data_year)
    cap = _legislated_cap(person, data_year, pension_type, parameters)
    weekly = reported / WEEKS_IN_YEAR
    share = np.divide(
        np.minimum(weekly, cap), cap, out=np.zeros_like(cap), where=cap > 0
    )
    return StatePensionSplit(
        data_year, pension_type, reported, share, np.maximum(weekly - cap, 0)
    )


def _rounding_tolerance(amount):
    """Allow for float32 storage of the report, share and weekly amount."""
    return 2 * np.maximum(FLOAT32.eps * amount, FLOAT32.smallest_subnormal)


def _check_split_inputs(data_year, reported, cap, share, addon):
    """Reject the first infeasible data-year split."""
    weekly = reported.astype(float) / WEEKS_IN_YEAR
    flat = share * cap
    tolerance = _rounding_tolerance(weekly)
    bad_share = (
        ~np.isfinite(share)
        | (share < 0)
        | (share > 1)
        | ((cap == 0) & (share != 0))
        | (flat > weekly + tolerance)
    )
    bad_addon = ~np.isfinite(addon) | (addon < -tolerance)
    bad_total = np.abs(flat + addon - weekly) > tolerance
    invalid = bad_share | bad_addon | bad_total
    if invalid.any():
        row = np.flatnonzero(invalid)[0]
        if bad_share[row]:
            variable = FLAT_SHARE
            reason = (
                "must be between zero and the share of the legislated full rate "
                "covered by the report, capped at one"
            )
        elif bad_addon[row]:
            variable = ADDON_WEEKLY_BASE
            reason = "must be non-negative"
        else:
            variable = ADDON_WEEKLY_BASE
            reason = f"must add up to the report excluding the age addition with {FLAT_SHARE}"
        raise ValueError(f"{variable} at row {row} in {data_year} {reason}.")


def state_pension_component_split(person, period, parameters):
    """Use the data-year split while the pension type stays the same."""
    fallback = state_pension_cap_split(person, period, parameters)
    data_year = fallback.data_year
    data_type = person("state_pension_type", data_year)
    cap = _legislated_cap(person, data_year, data_type, parameters)
    share = person(FLAT_SHARE, data_year)
    addon = person(ADDON_WEEKLY_BASE, data_year)
    _check_split_inputs(data_year, fallback.reported, cap, share, addon)
    same_type = (data_type != data_type.possible_values.NONE) & (
        fallback.pension_type == data_type
    )
    return fallback._replace(
        flat_share=np.where(same_type, share, fallback.flat_share),
        addon_weekly=np.where(same_type, np.maximum(addon, 0), fallback.addon_weekly),
    )

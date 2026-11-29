from typing import NamedTuple, Optional, Tuple

import numpy as np
from policyengine_core.periods import period as period_

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.supplied_inputs import supplied_by
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

FLAT_SHARE = "state_pension_flat_share"
ADDON_WEEKLY_BASE = "state_pension_addon_weekly_base"
FLOAT32 = np.finfo(np.float32)
# The flat-rate leaf under gov.dwp.state_pension for each paid type.
RATE_LEAVES = (("BASIC", "basic_state_pension"), ("NEW", "new_state_pension"))


def current_law_state_pension():
    """Current-law State Pension parameters (#2122).

    The processed parameters a current-law simulation has, without any
    reform, scenario modifier or override of this simulation's parameters.
    They are there while a reformed simulation is built, before its
    current-law baseline simulation is attached.
    """
    from policyengine_uk.tax_benefit_system import processed_parameters

    return processed_parameters().gov.dwp.state_pension


def rate_by_type(pension_type, rates, year):
    """Each person's full weekly rate for their type in a year; zero for NONE.

    Reads a type's rate only when someone has that type, so a year before the
    new State Pension needs no new State Pension rate.
    """
    rate = np.zeros(len(pension_type))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = np.where(has_type, getattr(rates, leaf).amount(year), rate)
    return rate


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

    def components(self, person, period, parameters):
        """basic, new and additional State Pension for the period, as stored.

        Each flat part reads its type's rate only when someone has the type.
        """
        types = self.pension_type.possible_values
        rates = parameters.gov.dwp.state_pension
        flat = []
        for kind, leaf in RATE_LEAVES:
            if (self.pension_type == types[kind]).any():
                rate = getattr(rates, leaf).amount(period)
                flat.append(self.flat_amount(rate, types[kind]))
            else:
                flat.append(np.zeros(len(self.reported)))
        additional = self.additional_amount(person, period, parameters)
        return tuple(np.asarray(part, dtype=np.float32) for part in (*flat, additional))


def _legislated_cap(data_year, pension_type):
    """Read the rates at which the data-year amount was reported (#2122)."""
    return rate_by_type(pension_type, current_law_state_pension(), data_year)


def state_pension_cap_split(person, period, parameters, *, data_year_type=False):
    """Split the data-year report at the cap for the chosen pension type."""
    data_year = state_pension_data_year(person, period)
    pension_type = person("state_pension_type", data_year if data_year_type else period)
    reported = person("state_pension_reported_excluding_age_addition", data_year)
    cap = _legislated_cap(data_year, pension_type)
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
    zero_report = weekly == 0
    checks = (
        (FLAT_SHARE, ~np.isfinite(share), "must be a finite number"),
        (ADDON_WEEKLY_BASE, ~np.isfinite(addon), "must be a finite number"),
        (
            FLAT_SHARE,
            (share < 0)
            | (share > 1)
            | ((cap == 0) & (share != 0))
            | (flat > weekly + tolerance),
            "must be between zero and the share of the legislated full rate "
            "covered by the report, capped at one",
        ),
        (FLAT_SHARE, zero_report & (share != 0), "must be zero for a zero report"),
        (ADDON_WEEKLY_BASE, addon < -tolerance, "must be non-negative"),
        (
            ADDON_WEEKLY_BASE,
            zero_report & (addon != 0),
            "must be zero for a zero report",
        ),
        (
            ADDON_WEEKLY_BASE,
            np.abs(flat + addon - weekly) > tolerance,
            f"must add up to the report excluding the age addition with {FLAT_SHARE}",
        ),
    )
    with np.errstate(invalid="ignore"):
        failures = [(variable, bad, reason) for variable, bad, reason in checks]
    invalid = np.logical_or.reduce([bad for _, bad, _ in failures])
    if invalid.any():
        row = np.flatnonzero(invalid)[0]
        variable, _, reason = next(check for check in failures if check[1][row])
        raise ValueError(f"{variable} at row {row} in {data_year} {reason}.")


def _supplied_split(
    person, cap_split
) -> Optional[Tuple[StatePensionSplit, np.ndarray]]:
    """The data-year split a dataset or user supplied, and who it applies to.

    None when neither input was supplied for the data year, so the model's
    own defaults are never checked or used in place of the cap split. The
    split applies to a person over State Pension age in the data year whose
    type in the period is their BASIC or NEW data-year type; everyone else
    keeps the cap split.
    """
    data_year = cap_split.data_year
    data_period = period_(data_year)
    supplied = {
        name: supplied_by(person, name, data_period)
        for name in (FLAT_SHARE, ADDON_WEEKLY_BASE)
    }
    if not any(supplied.values()):
        return None
    if not all(supplied.values()):
        missing, given = (
            (ADDON_WEEKLY_BASE, FLAT_SHARE)
            if supplied[FLAT_SHARE]
            else (FLAT_SHARE, ADDON_WEEKLY_BASE)
        )
        raise ValueError(
            f"{missing} must be supplied for {data_year} with {given}: the "
            "model uses the split only when both parts are supplied."
        )
    data_type = person("state_pension_type", data_year)
    share = person(FLAT_SHARE, data_year)
    addon = person(ADDON_WEEKLY_BASE, data_year)
    _check_split_inputs(
        data_year,
        cap_split.reported,
        _legislated_cap(data_year, data_type),
        share,
        addon,
    )
    uses = (
        (data_type != data_type.possible_values.NONE)
        & (cap_split.pension_type == data_type)
        & person("is_SP_age", data_year)
    )
    split = cap_split._replace(
        flat_share=np.where(uses, share, cap_split.flat_share),
        addon_weekly=np.where(uses, np.maximum(addon, 0), cap_split.addon_weekly),
    )
    return split, uses


def _fit_addon_to_total(flat, target):
    """A float32 add-on that brings a float32 flat part exactly to a total.

    Returns the flat part, the add-on, and where their float32 sum equals the
    total exactly. The flat part is lowered to the total where it exceeds it.
    Where it lies halfway between two steps of the total, round-half-to-even
    can rule out every add-on, so it is lowered by one of its own float32
    steps, far below a penny, and the add-on fitted again.
    """
    flat = np.minimum(flat, target)
    addon = np.zeros_like(target)
    exact = np.zeros(np.shape(target), dtype=bool)
    for _ in range(4):
        candidate = np.maximum(target - flat, np.float32(0))
        for _ in range(4):
            total = flat + candidate
            low, high = total < target, total > target
            candidate = np.where(
                low, np.nextafter(candidate, np.float32(np.inf)), candidate
            )
            candidate = np.where(
                high,
                np.maximum(np.nextafter(candidate, np.float32(-np.inf)), 0),
                candidate,
            )
        hit = ~exact & (flat + candidate == target)
        addon = np.where(hit, candidate, addon)
        exact = exact | hit
        if exact.all():
            break
        flat = np.where(exact, flat, np.nextafter(flat, np.float32(0)))
    return flat, addon, exact


def state_pension_components(person, period, parameters):
    """basic, new and additional State Pension for the period.

    The cap split gives them unless a dataset or user supplied the data-year
    split (``_supplied_split``). Where the split applies, the flat part pays
    the supplied share of the period's full rate and the add-on rises with
    September CPI from the data year. In the data year, where the full rate
    is the legislated one, the add-on is the rest of the report, fitted so the
    float32 total equals the cap split's exactly; State Pension, and so every
    data-year result that reads it, then does not move.
    """
    cap_split = state_pension_cap_split(person, period, parameters)
    cap_parts = cap_split.components(person, period, parameters)
    supplied = _supplied_split(person, cap_split)
    if supplied is None:
        return cap_parts
    split, uses = supplied
    basic, new, additional = split.components(person, period, parameters)
    if period.start.year == split.data_year:
        rate = rate_by_type(
            split.pension_type, parameters.gov.dwp.state_pension, period
        )
        legislated = rate == _legislated_cap(split.data_year, split.pension_type)
        flat, fitted, exact = _fit_addon_to_total(
            basic + new, cap_parts[0] + cap_parts[1] + cap_parts[2]
        )
        refit = uses & legislated
        is_basic = split.pension_type == split.pension_type.possible_values.BASIC
        basic = np.where(refit & is_basic, flat, basic)
        new = np.where(refit & ~is_basic, flat, new)
        additional = np.where(refit, fitted, additional)
        # A total no float32 add-on reaches keeps the cap split's parts.
        uses = uses & (exact | ~refit)
    return tuple(
        np.where(uses, part, cap_part).astype(np.float32)
        for part, cap_part in zip((basic, new, additional), cap_parts)
    )

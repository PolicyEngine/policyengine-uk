from typing import NamedTuple, Optional, Tuple

import numpy as np
from policyengine_core.periods import period as period_

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.supplied_inputs import stored_as_input, supplied_input
from policyengine_uk.variables.gov.dwp.state_pension_age_addition import (
    state_pension_data_year,
)

FLAT_SHARE = "state_pension_flat_share"
ADDON_WEEKLY_BASE = "state_pension_addon_weekly_base"
# The components state_pension_component returns, by index.
COMPONENTS = (
    "basic_state_pension",
    "new_state_pension",
    "additional_state_pension",
)
BASIC, NEW, ADDITIONAL = range(len(COMPONENTS))
FLOAT32 = np.finfo(np.float32)
# The flat-rate leaf under gov.dwp.state_pension for each paid type, in the
# order of the flat components (BASIC, NEW).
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


def direct_component_stored(person, period) -> bool:
    """Whether basic, new or additional State Pension is stored for the
    period as an input, supplied or the model's own.

    Core reads a stored component in place of its formula, so a supplied
    split could not keep the components' total. All three then take the cap
    split for the period, as they did before the split inputs existed.
    """
    return any(stored_as_input(person, name, period) for name in COMPONENTS)


class _Report(NamedTuple):
    data_year: int
    reported: np.ndarray  # the data-year report excluding the age addition
    weekly: np.ndarray  # the same, per week
    pension_type: np.ndarray  # in the period


def _report(person, period, type_year=None) -> _Report:
    data_year = state_pension_data_year(person, period)
    reported = person("state_pension_reported_excluding_age_addition", data_year)
    pension_type = person(
        "state_pension_type", period if type_year is None else type_year
    )
    return _Report(data_year, reported, reported / WEEKS_IN_YEAR, pension_type)


def _cap_share(weekly, rate):
    """The share of a full rate that the weekly report covers, capped at one.

    ``rate`` is a scalar, so the float32 report keeps a float32 quotient, as
    it did before the split inputs existed.
    """
    return np.divide(
        np.minimum(weekly, rate),
        rate,
        out=np.zeros_like(weekly, dtype=float),
        where=rate > 0,
    )


def _uprating(parameters, period, data_year):
    """September CPI from the data year to the period: one in the data year."""
    if period.start.year == data_year:
        return 1.0
    september_cpi = parameters.gov.economic_assumptions.indices.september_cpi_uprating
    return september_cpi(period) / september_cpi(data_year)


def _cap_component(person, period, parameters, report, component):
    """One component of the cap split of the data-year report.

    A flat part pays the period's full rate in the share of the data year's
    legislated full rate that the report covers, and reads only its own
    type's rates. The additional part is the report above that full rate,
    uprated by September CPI from the data year, from State Pension age. Each
    part reads a type's rates only when someone has the type.
    """
    data_year, _, weekly, pension_type = report
    types = pension_type.possible_values
    if component == ADDITIONAL:
        cap = rate_by_type(pension_type, current_law_state_pension(), data_year)
        amount = np.where(pension_type != types.NONE, np.maximum(weekly - cap, 0), 0)
        return (
            person("is_SP_age", period)
            * amount
            * _uprating(parameters, period, data_year)
            * WEEKS_IN_YEAR
        )
    kind, leaf = RATE_LEAVES[component]
    has_type = pension_type == types[kind]
    if not has_type.any():
        return np.zeros(len(weekly))
    share = _cap_share(
        weekly, getattr(current_law_state_pension(), leaf).amount(data_year)
    )
    rate = getattr(parameters.gov.dwp.state_pension, leaf).amount(period)
    return np.where(has_type, share * rate, 0) * WEEKS_IN_YEAR


def state_pension_cap_components(person, period, parameters):
    """basic, new and additional State Pension under the cap split."""
    report = _report(person, period)
    return tuple(
        np.asarray(
            _cap_component(person, period, parameters, report, component),
            dtype=np.float32,
        )
        for component in range(len(COMPONENTS))
    )


def data_year_cap_split(person, period) -> Tuple[np.ndarray, np.ndarray]:
    """The cap split of the data-year report for the data-year type.

    The share of the legislated full rate that the weekly report covers,
    capped at one, and the weekly amount above that rate: the defaults of
    the split inputs.
    """
    data_year, _, weekly, pension_type = _report(
        person, period, type_year=state_pension_data_year(person, period)
    )
    rates = current_law_state_pension()
    share = np.zeros(len(weekly))
    for kind, leaf in RATE_LEAVES:
        has_type = pension_type == pension_type.possible_values[kind]
        if has_type.any():
            rate = getattr(rates, leaf).amount(data_year)
            share = np.where(has_type, _cap_share(weekly, rate), share)
    cap = rate_by_type(pension_type, rates, data_year)
    return share, np.maximum(weekly - cap, 0)


def _rounding_tolerance(amount):
    """Allow for float32 storage of the report, share and weekly amount."""
    return 2 * np.maximum(FLOAT32.eps * amount, FLOAT32.smallest_subnormal)


def _check_split_inputs(data_year, reported, cap, share, addon):
    """Reject the first infeasible data-year split.

    The finiteness checks come first for each row, and the arithmetic ignores
    the invalid operations a nonfinite input causes, so a nonfinite input
    gets its own error whatever NumPy's error settings.
    """
    with np.errstate(invalid="ignore", over="ignore"):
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
                "must add up to the report excluding the age addition with "
                f"{FLAT_SHARE}",
            ),
        )
    invalid = np.logical_or.reduce([bad for _, bad, _ in checks])
    if invalid.any():
        row = np.flatnonzero(invalid)[0]
        variable, _, reason = next(check for check in checks if check[1][row])
        raise ValueError(f"{variable} at row {row} in {data_year} {reason}.")


def _supplied_split(
    person, report
) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """The data-year split a dataset or user supplied, checked.

    Both inputs must be supplied for the data year itself; an input for any
    other year is not the data-year split, so it is ignored. None when
    neither was supplied for the data year, so the model's own defaults are
    never checked or used in place of the cap split.
    """
    data_year = report.data_year
    data_period = period_(data_year)
    supplied = {
        name: supplied_input(person, name, data_period)
        for name in (FLAT_SHARE, ADDON_WEEKLY_BASE)
    }
    if all(value is None for value in supplied.values()):
        return None
    if any(value is None for value in supplied.values()):
        missing, given = (
            (ADDON_WEEKLY_BASE, FLAT_SHARE)
            if supplied[FLAT_SHARE] is not None
            else (FLAT_SHARE, ADDON_WEEKLY_BASE)
        )
        raise ValueError(
            f"{missing} must be supplied for {data_year} with {given}: the "
            "model uses the split only when both parts are supplied for the "
            "data year."
        )
    share, addon = (
        np.asarray(supplied[name], dtype=float)
        for name in (FLAT_SHARE, ADDON_WEEKLY_BASE)
    )
    data_type = person("state_pension_type", data_year)
    cap = rate_by_type(data_type, current_law_state_pension(), data_year)
    _check_split_inputs(data_year, report.reported, cap, share, addon)
    return share, addon, data_type


def _split_component(person, period, parameters, report, share, addon, component):
    """One component under a supplied split, for every row.

    A flat part pays the period's full rate in the supplied share; the
    additional part is the supplied add-on, uprated by September CPI from
    the data year, from State Pension age. An add-on within rounding
    tolerance below zero counts as zero.
    """
    data_year, _, weekly, pension_type = report
    types = pension_type.possible_values
    if component == ADDITIONAL:
        eligible = person("is_SP_age", period) & (pension_type != types.NONE)
        return (
            eligible
            * np.maximum(addon, 0)
            * _uprating(parameters, period, data_year)
            * WEEKS_IN_YEAR
        )
    kind, leaf = RATE_LEAVES[component]
    has_type = pension_type == types[kind]
    if not has_type.any():
        return np.zeros(len(weekly))
    rate = getattr(parameters.gov.dwp.state_pension, leaf).amount(period)
    return np.where(has_type, share * rate, 0) * WEEKS_IN_YEAR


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


def _data_year_components(person, period, parameters, report, share, addon, uses):
    """All three components in the data year under a supplied split.

    Where the period's full rate is the legislated one, the add-on is the
    rest of the cap split's total, fitted so the float32 total equals it
    exactly (``_fit_addon_to_total``); State Pension, and so every data-year
    result that reads it, then does not move. A total no float32 add-on
    reaches keeps the cap split. Where a reform sets another full rate for
    the data year, the supplied split pays it as in any other year.
    """
    cap = [
        np.asarray(
            _cap_component(person, period, parameters, report, component),
            dtype=np.float32,
        )
        for component in range(len(COMPONENTS))
    ]
    split = [
        np.asarray(
            _split_component(
                person, period, parameters, report, share, addon, component
            ),
            dtype=np.float32,
        )
        for component in range(len(COMPONENTS))
    ]
    pension_type = report.pension_type
    rate = rate_by_type(pension_type, parameters.gov.dwp.state_pension, period)
    legislated = rate == rate_by_type(
        pension_type, current_law_state_pension(), report.data_year
    )
    flat, fitted, exact = _fit_addon_to_total(
        split[BASIC] + split[NEW], cap[BASIC] + cap[NEW] + cap[ADDITIONAL]
    )
    refit = uses & legislated
    is_basic = pension_type == pension_type.possible_values.BASIC
    split[BASIC] = np.where(refit & is_basic, flat, split[BASIC])
    split[NEW] = np.where(refit & ~is_basic, flat, split[NEW])
    split[ADDITIONAL] = np.where(refit, fitted, split[ADDITIONAL])
    uses = uses & (exact | ~refit)
    return tuple(
        np.where(uses, part, cap_part).astype(np.float32)
        for part, cap_part in zip(split, cap)
    )


def state_pension_component(person, period, parameters, component):
    """basic (BASIC), new (NEW) or additional (ADDITIONAL) State Pension.

    The cap split gives it unless both split inputs were supplied for the
    data year (``_supplied_split``) and no component is stored for the
    period (``direct_component_stored``). The supplied split applies to a
    person over State Pension age in the data year whose type in the period
    is their BASIC or NEW data-year type; everyone else keeps the cap split.
    Outside the data year each component is worked out on its own, reading
    only what it needs; in the data year all three are fitted together
    (``_data_year_components``).
    """
    report = _report(person, period)
    if not direct_component_stored(person, period):
        supplied = _supplied_split(person, report)
        if supplied is not None:
            share, addon, data_type = supplied
            uses = (
                (data_type != data_type.possible_values.NONE)
                & (report.pension_type == data_type)
                & person("is_SP_age", report.data_year)
            )
            if uses.any():
                if period.start.year == report.data_year:
                    return _data_year_components(
                        person, period, parameters, report, share, addon, uses
                    )[component]
                return np.where(
                    uses,
                    _split_component(
                        person, period, parameters, report, share, addon, component
                    ),
                    _cap_component(person, period, parameters, report, component),
                )
    return _cap_component(person, period, parameters, report, component)

from datetime import date
from pathlib import Path

import numpy as np
import yaml

_LEGACY_PATH = (
    Path(__file__).parents[1]
    / "parameters"
    / "gov"
    / "simulation"
    / "microdata_vat_coverage.yaml"
)
# The declared value of the deprecated combined factor. A reform that moves the
# parameter away from it is honoured; otherwise the two factors are used.
LEGACY_COVERAGE_DEFAULT = float(
    list(yaml.safe_load(_LEGACY_PATH.read_text())["values"].values())[-1]
)


def vat_grossing_factor(simulation_parameters):
    """Factor that household VAT on recorded consumption is divided by.

    The product of survey consumption coverage and the household share of VAT
    liabilities, unless a reform has set the deprecated combined parameter
    `microdata_vat_coverage` to another value, in which case that value is used
    so that existing reforms keep working.
    """
    legacy = simulation_parameters.microdata_vat_coverage
    if not np.isclose(legacy, LEGACY_COVERAGE_DEFAULT):
        return legacy
    return (
        simulation_parameters.vat.survey_consumption_coverage
        * simulation_parameters.vat.household_share_of_receipts
    )


def hospitality_periods(schedule, year):
    """Count fiscal-year days by treatment, keeping actual transaction dates."""
    start, end = date(year, 4, 6), date(year + 1, 4, 6)
    boundaries = {start, end}
    for leaf in (schedule.reduced, schedule.intermediate_rate):
        for entry in leaf.values_list:
            if start.isoformat() < entry.instant_str < end.isoformat():
                boundaries.add(date.fromisoformat(entry.instant_str))
    dates = sorted(boundaries)
    reduced = intermediate = 0
    rate = 0.0
    for first, last in zip(dates, dates[1:]):
        days = (last - first).days
        if schedule.reduced(first.isoformat()):
            reduced += days
        elif value := schedule.intermediate_rate(first.isoformat()):
            intermediate += days
            rate += days * value
    standard = (end - start).days - reduced - intermediate
    return standard, reduced, intermediate, rate / intermediate if intermediate else 0


def confirmed_bills(household, period, *, direct=True):
    """Gross off-grid bills, optionally restricted to separate charges."""
    confirmed = household("confirmed_off_grid_heating_bills", period)
    if not np.any(confirmed):
        return 0
    bills = np.maximum(household("liquid_fuel_consumption", period), 0) + np.maximum(
        household("solid_fuel_consumption", period), 0
    )
    housing = household("housing_water_and_electricity_consumption", period)
    capped = np.where(housing > 0, np.minimum(bills, housing), bills)
    if direct and np.any(confirmed & (housing <= 0) & (bills > 0)):
        # A standalone bill cannot be removed from the receipts estimate.
        estimating = household("full_rate_vat_expenditure_rate", period) == 0.5
        unnamed = household("consumption", period) > named_spending(household, period)
        capped = np.where((housing <= 0) & estimating & unnamed, 0, capped)
    return np.where(confirmed, capped, 0)


def identified_vat(household, period, vat, raw_vat, priced_rate, *, baseline=False):
    """Separate the receipts estimate from amounts taxed directly."""
    bills = confirmed_bills(household, period, direct=False)
    named, standard_named, direct = hospitality_vat(
        household, period, vat, baseline=baseline
    )
    if not np.any(named + bills):
        return raw_vat, 0

    total = household("consumption", period)
    housing = household("housing_water_and_electricity_consumption", period)
    included = np.where(housing > 0, bills, 0)
    identified = np.minimum(named + included, np.maximum(total, 0))
    fraction = identified / np.where(total > 0, total, 1)
    estimate = raw_vat * (1 - fraction)

    # Core records a supplied array, not which rows supplied the default.
    share = household("full_rate_vat_expenditure_rate", period)
    # With a standalone bill and unnamed spending we omit the bill's VAT.
    # The estimate covers at least standard VAT on the unnamed balance.
    # Moving down is safe if even half the named saving covers the omitted
    # VAT (then the midpoint is still at least the maximum liability).
    mixed = (bills > included) & (share == 0.5) & (total > named)
    omitted = np.asarray(bills, dtype=float) / (1 + priced_rate) * vat.reduced_rate
    retain = mixed & (2 * omitted > named * vat.standard_rate - direct)
    estimate = np.where(retain, raw_vat, estimate)
    direct = np.where(retain, 0, direct)
    entered = ((identified > 0) | (bills > included)) & (share != 0.5)
    standard = household("full_rate_vat_consumption", period)
    rest = np.clip(standard - standard_named, 0, np.maximum(total - identified, 0))
    return np.where(entered, 0, estimate), direct + np.where(
        entered, rest * vat.standard_rate, 0
    )


def named_spending(household, period):
    """Cap the two net amounts at their parents and total consumption."""
    meals = household("qualifying_hospitality_spending", period)
    tickets = household("qualifying_admissions_spending", period)
    if not np.any((meals > 0) | (tickets > 0)):
        return 0

    meals = np.clip(
        meals, 0, np.maximum(household("restaurants_and_hotels_consumption", period), 0)
    )
    tickets = np.clip(
        tickets, 0, np.maximum(household("recreation_consumption", period), 0)
    )
    total = household("consumption", period)
    return np.minimum(meals + tickets, np.maximum(total, 0))


def hospitality_vat(household, period, vat, *, baseline=False):
    """Keep the unnamed standard base fixed when relief dates change."""
    identified = named_spending(household, period)
    if not np.any(identified):
        return 0, 0, 0

    tree = household.simulation.tax_benefit_system.parameters
    year = period.start.year
    original = hospitality_periods(tree.baseline.gov.hmrc.vat.hospitality, year)
    current = (
        original
        if baseline
        else hospitality_periods(tree.gov.hmrc.vat.hospitality, year)
    )
    entered = household("full_rate_vat_expenditure_rate", period) != 0.5
    if not any(current[1:3]):
        identified = np.where(entered, identified, 0)

    limit = np.where(
        entered,
        np.maximum(household("full_rate_vat_consumption", period), 0),
        identified,
    )
    standard_named, direct = allocate_hospitality(
        household, period, vat, identified, original, limit
    )
    if current != original:
        _, direct = allocate_hospitality(
            household, period, vat, identified, current, limit
        )
    return identified, standard_named, direct


def allocate_hospitality(household, period, vat, identified, calendar, limit):
    standard, reduced, intermediate, rate = calendar

    # A reported zero rules out that period. Only unknown periods share
    # the balance, in proportion to their lengths.
    remaining = identified
    # Two period totals and the annual total can each round by half a penny.
    # At £100,000 one step is already most of a penny.
    slack = 0.015 + 4 * np.spacing(np.asarray(identified, dtype=np.float32))
    direct = np.zeros_like(identified)
    days = standard
    weighted = standard * vat.standard_rate
    for name, length, applicable in (
        ("reduced_hospitality_spending", reduced, vat.reduced_rate),
        ("intermediate_hospitality_spending", intermediate, rate),
    ):
        if not length:
            continue
        amount = household(name, period)
        unknown = amount < 0
        actual = np.clip(amount, 0, identified)
        if np.any(actual > remaining + slack):
            raise ValueError(
                "Hospitality period totals overlap or exceed annual spending"
            )
        remaining = np.maximum(remaining - actual, 0)
        direct += actual * applicable
        days = days + unknown * length
        weighted = weighted + unknown * length * applicable
    if not (reduced or intermediate):
        return identified, identified * vat.standard_rate

    # Spread any excess over unreported relief days. If none remain,
    # use the relief rates in force, weighted by their active days.
    open_days = days - standard
    relief_rate = np.where(
        open_days > 0,
        (weighted - standard * vat.standard_rate) / np.maximum(open_days, 1),
        (reduced * vat.reduced_rate + intermediate * rate) / (reduced + intermediate),
    )
    normal = np.minimum(remaining * standard / np.maximum(days, 1), limit)
    balance = normal * vat.standard_rate + (remaining - normal) * relief_rate
    return normal, direct + balance

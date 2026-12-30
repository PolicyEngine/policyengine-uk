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


def confirmed_bills(household, period, *, in_housing=False):
    """Gross off-grid bills, including standalone bills only for direct VAT."""
    confirmed = household("confirmed_off_grid_heating_bills", period)
    if not np.any(confirmed):
        return 0
    bills = np.maximum(household("liquid_fuel_consumption", period), 0) + np.maximum(
        household("solid_fuel_consumption", period), 0
    )
    housing = household("housing_water_and_electricity_consumption", period)
    capped = np.where(
        housing > 0, np.minimum(bills, housing), 0 if in_housing else bills
    )
    return np.where(confirmed, capped, 0)


def identified_vat(household, period, vat, raw_vat, *, baseline=False):
    """Separate the receipts estimate from amounts taxed directly."""
    bills = confirmed_bills(household, period, in_housing=True)
    named, standard_named, direct = hospitality_vat(
        household, period, vat, baseline=baseline
    )
    if not np.any(named + bills):
        return raw_vat, 0

    total = household("consumption", period)
    identified = np.minimum(named + bills, np.maximum(total, 0))
    fraction = identified / np.where(total > 0, total, 1)
    estimate = raw_vat * (1 - fraction)

    # Core records a supplied array, not which rows supplied the default.
    share = household("full_rate_vat_expenditure_rate", period)
    entered = (identified > 0) & (share != 0.5)
    standard = household("full_rate_vat_consumption", period)
    rest = np.clip(standard - standard_named, 0, np.maximum(total - identified, 0))
    return np.where(entered, 0, estimate), direct + np.where(
        entered, rest * vat.standard_rate, 0
    )


def hospitality_vat(household, period, vat, *, baseline=False):
    """Return identified spending, its standard-rated part and direct VAT."""
    meals = household("qualifying_hospitality_spending", period)
    tickets = household("qualifying_admissions_spending", period)
    if not np.any((meals > 0) | (tickets > 0)):
        return 0, 0, 0

    tree = household.simulation.tax_benefit_system.parameters
    schedule = (tree.baseline if baseline else tree).gov.hmrc.vat.hospitality
    standard, reduced, intermediate, rate = hospitality_periods(
        schedule, period.start.year
    )
    if not (reduced or intermediate):
        return 0, 0, 0

    meals = np.clip(
        meals, 0, np.maximum(household("restaurants_and_hotels_consumption", period), 0)
    )
    tickets = np.clip(
        tickets, 0, np.maximum(household("recreation_consumption", period), 0)
    )
    total = household("consumption", period)
    identified = np.minimum(meals + tickets, np.maximum(total, 0))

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
    # A full-year relief can leave no unreported days for the balance.
    divisor = np.where(days > 0, days, 1)
    balance = np.where(
        days > 0, remaining * weighted / divisor, remaining * vat.reduced_rate
    )
    return identified, remaining * standard / divisor, direct + balance

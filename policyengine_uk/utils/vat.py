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


def hospitality_vat(household, period, vat, raw_vat, *, baseline=False):
    """Return the remaining estimated VAT and the direct liability separately."""
    meals = household("qualifying_hospitality_spending", period)
    tickets = household("qualifying_admissions_spending", period)
    if not np.any((meals > 0) | (tickets > 0)):
        return raw_vat, 0

    tree = household.simulation.tax_benefit_system.parameters
    schedule = (tree.baseline if baseline else tree).gov.hmrc.vat.hospitality
    standard, reduced, intermediate, rate = hospitality_periods(
        schedule, period.start.year
    )
    if not (reduced or intermediate):
        return raw_vat, 0

    meals = np.clip(
        meals, 0, np.maximum(household("restaurants_and_hotels_consumption", period), 0)
    )
    tickets = np.clip(
        tickets, 0, np.maximum(household("recreation_consumption", period), 0)
    )
    total = household("consumption", period)
    identified = np.minimum(meals + tickets, np.maximum(total, 0))
    # Both estimated bases are shares of the same consumption total.
    fraction = identified / np.where(total > 0, total, 1)
    estimate = raw_vat * (1 - fraction)

    # A reported zero rules out that period. Only unknown periods share
    # the balance, in proportion to their lengths.
    remaining = identified
    # Half a penny, and the few steps that adding stored amounts can lose.
    # At £100,000 one step is already most of a penny.
    slack = 0.005 + 4 * np.spacing(np.asarray(identified, dtype=np.float32))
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
    return estimate, direct + remaining * weighted / days

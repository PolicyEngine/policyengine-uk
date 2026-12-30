from fractions import Fraction
from math import ceil, floor, inf, nextafter

import numpy as np
from policyengine_core.simulations.simulation import _uprating_index_value

from policyengine_uk.model_api import *

HOUSE_PRICES = "gov.economic_assumptions.indices.obr.house_prices"
# The mark of a dataset's projected years (uprate_residential_property).
SOURCE_YEAR = "residential_property_source_year"


def thresholds_in_the_prices_of(period, thresholds, household, value_name, above=False):
    """The value of the home and the bands' 2026 limits in the same prices.

    Growing a home's value with the price index rounds it, which can put a home
    worth exactly a limit in the band below. So the value is taken as it was
    entered, and the 2026 limits are moved to the prices of that year.

    A home worth exactly a limit is in the band that starts there. With
    ``above`` it is still in the band below: compare with ``>``.
    """
    simulation = household.simulation
    index = simulation.tax_benefit_system.parameters.get_child(HOUSE_PRICES)

    def level(instant):
        return _uprating_index_value(index, instant)

    valuation = level("2026-01-01")
    holder = simulation.get_holder(value_name)
    latest = max(
        (
            stored
            for stored in holder.get_input_periods(simulation.branch_name)
            if stored.start <= period.start
        ),
        key=lambda stored: stored.start,
        default=None,
    )
    variable = simulation.tax_benefit_system.get_variable(value_name)
    calculated = variable.get_formula(period) or variable.adds or variable.subtracts
    formula_level = None
    if latest and latest.start < period.start and calculated:
        # Use the reform's valuation, retaining the entry basis for rounding
        # an inclusive band edge grown by the same index as the home.
        if not above:
            formula_level = level(latest.start)
        latest = None
    values = None
    given = level(latest.start) if latest else None
    grown = 1
    root_level = None
    projected = None
    if latest:
        values = holder.get_array(latest, simulation.branch_name)
        years = getattr(simulation.dataset, "datasets", {})
        projection = years.get(latest.start.year)
        table = projection.household if projection is not None else None
        source = None
        if table is not None and value_name in table:
            # A later set_input can replace even a projected year. Compare in
            # the same household order as the simulation's dataset loader.
            order = np.argsort(table["household_id"].to_numpy())
            stored_values = table[value_name].to_numpy()[order]
            if values.shape == stored_values.shape and (
                not above or np.array_equal(values, stored_values)
            ):
                source = table.attrs.get(SOURCE_YEAR)
        source_level = level(f"{source}-01-01") if source is not None else None
        if source_level and given is not None:
            # The dataset grew these values from an earlier year. The original
            # values say the same without rounding: use them if the dataset
            # still holds them and they grow to exactly these. An edited year
            # stands for itself, and the limits grow in the same step.
            step = given / source_level
            original = years[source].household if source in years else {}
            matches = np.zeros(values.shape, dtype=bool)
            if value_name in original:
                order = np.argsort(original["household_id"].to_numpy())
                entered = original[value_name].to_numpy(dtype=values.dtype)[order]
                if entered.shape == values.shape:
                    matches = (values == stored_values) & (values == entered * step)
            if matches.any() and (not above or matches.all()):
                if matches.all():
                    values = entered
                else:
                    # A zero projection loses the original band. Keep each
                    # untouched entry and compare edits in their own prices.
                    projected = matches
                    edit_level = given or valuation
                    values = np.where(matches, entered, values)
                given = source_level
                # A year cut out of a projection was itself grown before.
                root = original.attrs.get(SOURCE_YEAR)
                root_level = level(f"{root}-01-01") if root is not None else None
            elif step and np.array_equal(values, stored_values):
                given, grown = source_level, step

    # Core carries a value forward unchanged from a zero index. Compare
    # in the requested year's prices when there is no usable entry basis.
    if values is None or not given > 0:
        values = household(value_name, period)
        given = level(period.start)
        grown = 1
        root_level = formula_level if given and given > 0 else None

    def limit(threshold, given, grown):
        """The threshold in the prices of ``given``, times ``grown``."""
        ratio = (
            Fraction(str(given)) / Fraction(str(valuation))
            if valuation and given
            else 1
        )
        pence = Fraction(str(threshold)) * 100 * ratio
        boundary = float(pence / 100)
        if above:
            # A home of exactly the limit can be entered as the product of the
            # stored numbers, a hair above. A whole penny above still counts.
            boundary = max(
                boundary, threshold * (given / valuation if ratio != 1 else 1)
            )
            if pence < ceil(pence) and boundary >= ceil(pence) / 100:
                boundary = nextafter(ceil(pence) / 100, -inf)
            return boundary * grown
        # Keep the stored boundary for sub-penny inputs, except when it
        # rounds down onto a whole penny strictly below the exact limit.
        if pence > floor(pence) and boundary == floor(pence) / 100:
            boundary = nextafter(boundary, inf)
        return boundary * grown

    def move(threshold):
        if not np.isfinite(threshold):
            return threshold
        moved = limit(threshold, given, grown)
        if root_level:
            # The home was entered for an earlier year still. Growing that
            # year's limit in the same step rounds it as it rounded the home.
            closest = max if above else min
            moved = closest(moved, limit(threshold, root_level, given / root_level))
        if projected is not None:
            return np.where(projected, moved, limit(threshold, edit_level, 1))
        return moved

    return values, [move(threshold) for threshold in thresholds]


def surcharge_on_home(household, value_name, country_name, period, parameters):
    """The year's charge on one home per household, nil outside England.

    The main residence and an additional home both use this, so that the same
    bands apply to each. Call it only for 2028 or later: the charge has no
    amounts before then.
    """
    charge_scale = parameters(
        period
    ).gov.hmrc.council_tax.high_value_surcharge.amount.copy()
    values, charge_scale.thresholds = thresholds_in_the_prices_of(
        period, charge_scale.thresholds, household, value_name
    )
    country = household(country_name, period)
    in_england = country == country.possible_values.ENGLAND
    # SingleAmountTaxScale.calc needs one set of scalar thresholds. For
    # mixed entry years select the highest band reached by each household.
    if any(np.ndim(edge) for edge in charge_scale.thresholds):
        reached = [values >= edge for edge in reversed(charge_scale.thresholds)]
        return where(in_england, np.select(reached, charge_scale.amounts[::-1]), 0)
    return where(in_england, charge_scale.calc(values), 0)


class high_value_council_tax_surcharge_liability(Variable):
    value_type = float
    entity = Household
    label = "High Value Council Tax Surcharge owed for the year"
    documentation = (
        "The surcharge the household owes for the year, whether it pays now "
        "or defers, before any reform that abolishes council tax: the tax "
        "totals leave the surcharge out then. "
        "Additional annual surcharge on owners of residential property in England "
        "worth at least £2 million in 2026 prices. Owners, not occupiers, are "
        "liable, so the household is charged on its main residence only where it "
        "owns that home (owned outright or with a mortgage). It is also charged "
        "on one additional home, let or not, where additional_home_value and "
        "additional_home_country are entered; each home has its own band. No "
        "other let property or second home is charged. In particular, "
        "other_residential_property_value is not: it adds several properties "
        "together and does not say where they are. The annual OBR house-price "
        "index provides a proxy for converting simulated values to the 2026 "
        "valuation basis."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
    ]

    def formula(household, period, parameters):
        if period.start.year < 2028:
            return 0

        # Owners, rather than occupiers, are liable (Budget 2025 HVCTS policy
        # paper; MHCLG consultation, "Scope of the surcharge").
        tenure = household("tenure_type", period)
        tenures = tenure.possible_values
        owns_home = (tenure == tenures.OWNED_OUTRIGHT) | (
            tenure == tenures.OWNED_WITH_MORTGAGE
        )

        main_home = owns_home * surcharge_on_home(
            household, "main_residence_value", "country", period, parameters
        )
        # An additional home is charged whatever the main home's tenure.
        return main_home + household(
            "high_value_council_tax_surcharge_additional_home", period
        )

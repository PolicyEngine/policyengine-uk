from decimal import Decimal

import numpy as np
from policyengine_core.simulations.simulation import _uprating_index_value

from policyengine_uk.model_api import *

HOUSE_PRICES = "gov.economic_assumptions.indices.obr.house_prices"


def thresholds_in_the_prices_of(period, thresholds, household, value_name):
    """The bands' 2026 thresholds, moved to the year's prices as the value was.

    A value entered for one year grows with house prices to the year asked
    for. A dataset's grows in two steps after its last projected year: from
    the year it was given for to its last year, and from there. In binary
    arithmetic two steps and one can differ in the last digit, which would
    put a home worth exactly a threshold in the band below. So the thresholds
    take the steps that the value took. No margin is added to them.
    """
    simulation = household.simulation
    index = simulation.tax_benefit_system.parameters.get_child(HOUSE_PRICES)

    def level(instant):
        return _uprating_index_value(index, instant)

    def growth(start, end):
        # As Core's uprating has it: an index at zero grows nothing.
        return end / start if start else 1

    valuation = level("2026-01-01")
    # The levels of the years that hold the value, the latest last. Any of
    # them can be the year it was given for: a dataset fills the later ones.
    held = [
        level(start)
        for start in sorted(
            stored.start
            for stored in simulation.get_holder(value_name).get_input_periods(
                simulation.branch_name
            )
            if stored.start <= period.start
        )
    ] or [valuation]

    def move(threshold):
        def exact(year_level):
            # The nearest stored number to the true product, so that an
            # amount entered for that year is compared with the true threshold.
            return float(
                Decimal(str(threshold))
                * Decimal(str(year_level))
                / Decimal(str(valuation))
            )

        in_last_year = min(exact(given) * growth(given, held[-1]) for given in held)
        return in_last_year * growth(held[-1], level(period.start))

    return [move(threshold) for threshold in thresholds]


def surcharge_on_home(household, value_name, country_name, period, parameters):
    """The year's charge on one home per household, nil outside England.

    The main residence and an additional home both use this, so that the same
    bands apply to each. Call it only for 2028 or later: the charge has no
    amounts before then.
    """
    charge_scale = parameters(
        period
    ).gov.hmrc.council_tax.high_value_surcharge.amount.copy()
    charge_scale.thresholds = thresholds_in_the_prices_of(
        period, charge_scale.thresholds, household, value_name
    )
    country = household(country_name, period)
    in_england = country == country.possible_values.ENGLAND
    return where(in_england, charge_scale.calc(household(value_name, period)), 0)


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

import numpy as np

from policyengine_uk.model_api import *

# A 2026 value can reach the charge year in more than one step: a dataset grows
# it to its last projected year, and Core grows it from there. The product of the
# steps can then differ from the single ratio that moves the bands in its last
# binary digits. This share of a band's threshold covers that and is under a
# thousandth of a penny on the £5 million band, so a home worth a penny less
# than a threshold stays below it.
GROWTH_ROUNDING = 1e-12


def surcharge_on_home(property_value, country, period, parameters):
    """The year's charge on one home per household, nil outside England.

    The main residence and an additional home both use this, so that the same
    bands apply to each. Call it only for 2028 or later: the charge has no
    amounts before then.
    """
    p = parameters(period)
    current_index = p.gov.economic_assumptions.indices.obr.house_prices
    baseline_index = parameters(
        "2026"
    ).gov.economic_assumptions.indices.obr.house_prices
    charge_scale = p.gov.hmrc.council_tax.high_value_surcharge.amount.copy()
    # Compare prices and fixed 2026 bands in the same stored precision;
    # inverse division can put a projected exact boundary in a lower band.
    charge_scale.thresholds = (
        np.array(charge_scale.thresholds, dtype=property_value.dtype)
        * (current_index / baseline_index)
        * (1 - GROWTH_ROUNDING)
    ).tolist()
    in_england = country == country.possible_values.ENGLAND
    return where(in_england, charge_scale.calc(property_value), 0)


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
            household("main_residence_value", period),
            household("country", period),
            period,
            parameters,
        )
        # An additional home is charged whatever the main home's tenure.
        return main_home + household(
            "high_value_council_tax_surcharge_additional_home", period
        )

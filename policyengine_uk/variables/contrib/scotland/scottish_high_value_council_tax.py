from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.high_value_council_tax_surcharge_liability import (
    thresholds_in_the_prices_of,
)


class scottish_high_value_council_tax(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    label = "Scottish high-value council tax addition"
    reference = "https://www.parliament.scot/bills-and-laws/bills/s7/council-tax-high-value-dwellings-etc-scotland-bill"
    documentation = (
        "Gross increase in Scottish council tax under proposed Bands I and J "
        "from 2028-29, before discounts, exemptions, transitional protection and "
        "Council Tax Reduction. The model uses the local Band D charge and the "
        "annual OBR house-price index as a proxy for the April 2026 valuation "
        "basis. It covers owner-occupied main residences with property values "
        "and a local authority or specified Band D charge. The proposed bands "
        "apply more broadly to qualifying dwellings. A home with the "
        "disabled band reduction pays the ratio of the band below: band H for "
        "band I, and band I for band J."
    )

    def formula_2028(household, period, parameters):
        fiscal_start = f"{period.start.year}-04-01"
        p = parameters(fiscal_start).gov.contrib.scotland.high_value_council_tax
        if not p.in_effect:
            return 0

        country = household("country", period)
        tenure = household("tenure_type", period)
        owns_home = (tenure == tenure.possible_values.OWNED_OUTRIGHT) | (
            tenure == tenure.possible_values.OWNED_WITH_MORTGAGE
        )
        value = household("main_residence_value", period)
        # The thresholds take the same steps between years as the value, so a
        # home worth exactly a threshold in April 2026 never counts as worth more.
        threshold_i, threshold_j = np.array(
            thresholds_in_the_prices_of(
                period,
                [p.band_i_threshold, p.band_j_threshold],
                household,
                "main_residence_value",
            ),
            dtype=value.dtype,
        )
        # A home with the disabled band reduction is charged the band below
        # (regulation 4(1) of SI 1992/1335).
        reduced = household("has_council_tax_disabled_band_reduction", period)
        band_h_ratio = parameters(
            fiscal_start
        ).gov.local_authorities.council_tax.band_ratios.scotland.H
        ratio = select(
            [value > threshold_j, value > threshold_i],
            [
                where(reduced, p.band_i_ratio, p.band_j_ratio),
                where(reduced, band_h_ratio, p.band_i_ratio),
            ],
            default=0,
        )

        band_d = household("council_tax_band_d_amount", period)
        old_liability = household("simulated_council_tax", period)
        in_scotland = country == country.possible_values.SCOTLAND
        return where(
            in_scotland & owns_home, max_(band_d * ratio - old_liability, 0), 0
        )

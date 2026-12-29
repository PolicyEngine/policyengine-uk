from policyengine_uk.model_api import *
from policyengine_uk.utils.council_tax_projection import band_d_amounts_and_base_years
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class simulated_council_tax(Variable):
    value_type = float
    entity = Household
    label = "Simulated gross council tax"
    documentation = (
        "Gross annual council tax liability computed as the local authority's "
        "Band D amount multiplied by the statutory band ratio. Where "
        "has_council_tax_disabled_band_reduction is supplied, the ratio is "
        "that of the band below, or five ninths for a band A home. Before "
        "discounts, exemptions, premiums and Council Tax Reduction."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/5",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/74",
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/4",
        "https://www.legislation.gov.uk/uksi/1992/1335/regulation/4",
        "https://www.legislation.gov.uk/uksi/1999/756/regulation/3/made",
    )

    def formula(household, period, parameters):
        band_d = household("council_tax_band_d_amount", period)
        band = household(
            "council_tax_band_after_disabled_band_reduction", period
        ).decode_to_str()
        country = household("country", period).decode_to_str()
        council_tax = parameters(period).gov.local_authorities.council_tax
        ratios = council_tax.band_ratios

        # Look each band up once per nation: a traced simulation can record
        # every lookup, so one per household would grow the trace with the
        # number of households.
        names, index = np.unique(band, return_inverse=True)
        index = index.reshape(-1)
        ratio = np.ones_like(band_d, dtype=float)
        ratio_d = np.ones_like(band_d, dtype=float)
        for key, node in (
            ("ENGLAND", ratios.england),
            ("WALES", ratios.wales),
            ("SCOTLAND", ratios.scotland),
        ):
            table = node._children
            found = np.array([float(table.get(b, 1)) for b in names], dtype=float)
            ratio = np.where(country == key, found[index], ratio)
            ratio_d = np.where(country == key, float(node.D), ratio_d)

        # There is no band below A: a qualifying band A home pays five ninths of
        # the amount charged for band D. A band B home, reduced to band A, pays
        # the usual six ninths.
        valuation_band = household("council_tax_band", period)
        reduced_from_band_a = household(
            "has_council_tax_disabled_band_reduction", period
        ) & (valuation_band == valuation_band.possible_values.A)
        ratio = where(
            reduced_from_band_a,
            council_tax.disabled_band_reduction.band_a_ratio * ratio_d,
            ratio,
        )

        bill = band_d * ratio
        if not is_supplied_input(
            household, "council_tax_band_d_amount", period, band_d
        ):
            _, base = band_d_amounts_and_base_years(household, period, parameters)
            projected = base < period.start.year
            # Recover whole pence from Core's float32. Remove noise from
            # nine-decimal statutory ratios before rounding half pennies up.
            pence = np.rint(band_d.astype(float) * 100)
            bill = where(
                projected, np.floor(np.round(pence * ratio, 3) + 0.5) / 100, bill
            )
        # Northern Ireland uses domestic rates, not council tax.
        return np.where(country == "NORTHERN_IRELAND", 0, bill)

from policyengine_uk.model_api import *


class council_tax_disabled_band_reduction(Variable):
    value_type = float
    entity = Household
    label = "Council tax disabled band reduction"
    documentation = (
        "The amount taken off gross council tax for a home adapted for a "
        "disabled resident, before any discount. Homes in band B or above are "
        "charged the amount for the band below. Band A homes are charged a "
        "set share of the Band D amount, five ninths since April 2000. "
        "Northern Ireland has no council tax, so it is zero there."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/4",
        "https://www.legislation.gov.uk/uksi/1992/1335/made",
        "https://www.legislation.gov.uk/uksi/1999/756/made",
    )

    def formula(household, period, parameters):
        council_tax = parameters(period).gov.local_authorities.council_tax
        country = household("country", period).decode_to_str()
        band = household("council_tax_band", period).decode_to_str()
        charged = household("council_tax_charged_band", period).decode_to_str()
        reduction = np.zeros(len(band))
        for key, ratios in (
            ("ENGLAND", council_tax.band_ratios.england),
            ("WALES", council_tax.band_ratios.wales),
            ("SCOTLAND", council_tax.band_ratios.scotland),
        ):
            table = ratios._children
            for name in np.unique(band[country == key]):
                # England and Scotland have no band I.
                if name not in table:
                    continue
                here = (country == key) & (band == name)
                below = [table.get(b, 0) for b in charged[here]]
                if name == "A":
                    below = council_tax.disabled_band_reduction.band_a_ratio
                reduction[here] = float(table[name]) - np.asarray(below, dtype=float)
        band_d = household("council_tax_band_d_amount", period)
        reduced = household("has_council_tax_disabled_band_reduction", period)
        return where(reduced, band_d * reduction, 0)

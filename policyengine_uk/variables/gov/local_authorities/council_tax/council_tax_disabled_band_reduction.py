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
        reduced = household("has_council_tax_disabled_band_reduction", period)
        reduction = np.zeros(len(band))
        for key, ratios in (
            ("ENGLAND", council_tax.band_ratios.england),
            ("WALES", council_tax.band_ratios.wales),
            ("SCOTLAND", council_tax.band_ratios.scotland),
        ):
            table = ratios._children
            # Look each band up once per nation: a traced simulation can record
            # every lookup, so one per household would grow the trace.
            for name in np.unique(band[reduced & (country == key)]):
                # England and Scotland have no band I.
                if name not in table:
                    continue
                here = reduced & (country == key) & (band == name)
                if name == "A":
                    below = council_tax.disabled_band_reduction.band_a_ratio
                else:
                    # Every home here is charged the same band, the one below.
                    below = table[charged[here][0]]
                reduction[here] = float(table[name]) - float(below)
        band_d = household("council_tax_band_d_amount", period)
        return band_d * reduction

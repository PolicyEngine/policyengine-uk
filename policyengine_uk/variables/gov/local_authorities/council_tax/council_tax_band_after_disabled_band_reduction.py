from policyengine_core.enums import EnumArray

from policyengine_uk.model_api import *
from policyengine_uk.variables.input.council_tax_band import CouncilTaxBand


class council_tax_band_after_disabled_band_reduction(Variable):
    value_type = Enum
    possible_values = CouncilTaxBand
    default_value = CouncilTaxBand.D
    entity = Household
    label = "Council tax band after the disabled band reduction"
    documentation = (
        "The band whose amount the council charges. It is council_tax_band, "
        "or the band below it where the home qualifies for the disabled band "
        "reduction: the alternative valuation band of regulation 4 of SI "
        "1992/554 (England and Wales) and regulation 4(1) of SI 1992/1335 "
        "(Scotland). A band A home stays in band A here, and "
        "simulated_council_tax charges it a lower proportion instead. Band I "
        "exists in Wales only, so band I elsewhere is left alone, as is every "
        "home in Northern Ireland, which has no council tax."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/4",
        "https://www.legislation.gov.uk/uksi/1992/1335/regulation/4",
    )

    def formula(household, period, parameters):
        band = household("council_tax_band", period)
        reduced = household("has_council_tax_disabled_band_reduction", period)
        country = household("country", period).decode_to_str()
        # CouncilTaxBand stores A as index 0, B as 1 and so on.
        index = np.asarray(band)
        last = select(
            [country == "WALES", np.isin(country, ["ENGLAND", "SCOTLAND"])],
            [CouncilTaxBand.I.index, CouncilTaxBand.H.index],
            default=-1,
        )
        steps_down = reduced & (index > CouncilTaxBand.A.index) & (index <= last)
        return EnumArray(index - steps_down, CouncilTaxBand)

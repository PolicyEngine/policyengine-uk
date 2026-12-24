from policyengine_core.enums import EnumArray

from policyengine_uk.model_api import *
from policyengine_uk.variables.input.council_tax_band import CouncilTaxBand


class council_tax_charged_band(Variable):
    value_type = Enum
    possible_values = CouncilTaxBand
    default_value = CouncilTaxBand.D
    entity = Household
    label = "Council Tax band charged"
    documentation = (
        "The council tax band the household is charged on: the valuation band "
        "in council_tax_band, or the band below it for a home that gets the "
        "disabled band reduction. A band A home stays in band A, because its "
        "reduction is a smaller share of the Band D amount, not another band "
        "(see council_tax_disabled_band_reduction)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/4",
        "https://www.legislation.gov.uk/uksi/1992/1335/made",
    )

    def formula(household, period, parameters):
        # CouncilTaxBand stores A as index 0, B as 1 and so on.
        band = np.asarray(household("council_tax_band", period))
        reduced = household("has_council_tax_disabled_band_reduction", period)
        return EnumArray(where(reduced, max_(band - 1, 0), band), CouncilTaxBand)

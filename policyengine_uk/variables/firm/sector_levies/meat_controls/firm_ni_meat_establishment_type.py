from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class NIMeatEstablishmentType(Enum):
    POULTRY = "Poultry slaughterhouse"
    RED_MEAT_OR_GAME = "Red meat slaughterhouse or game handling establishment"
    NO_DISCOUNT = "Cutting plant or other establishment with no discount"


class firm_ni_meat_establishment_type(Variable):
    value_type = Enum
    possible_values = NIMeatEstablishmentType
    default_value = NIMeatEstablishmentType.NO_DISCOUNT
    entity = Firm
    label = "Northern Ireland meat establishment type (for the controls discount)"
    documentation = (
        "Which discount ladder applies to the firm's official control hours in "
        "Northern Ireland (charges guide 2026-27, Annex C and pages 18 to 19): "
        "poultry slaughterhouses, or red meat slaughterhouses and game handling "
        "establishments. Cutting plants get no discount. Defaults to no "
        "discount."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://assets.publishing.service.gov.uk/media/6a181d7759fb7a60f827f436/Charges_guide_for_Northern_Ireland__2026-27.pdf",
        "https://www.gov.uk/government/publications/charges-for-controls-in-meat-premises",
    )

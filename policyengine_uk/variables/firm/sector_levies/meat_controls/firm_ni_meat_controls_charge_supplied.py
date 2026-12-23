from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_meat_controls_charge_supplied(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland meat official controls: charge supplied by the firm"
    documentation = (
        "Net official controls charge in Northern Ireland the firm supplies "
        "itself: the whole charge for an establishment with overtime, Saturday, "
        "Sunday or bank holiday hours (whose discount the core-hours formula "
        "cannot compute, because Annex C fills the bands with veterinarian "
        "overtime before inspector core hours), plus any emergency slaughter "
        "and travel charges. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    unit = GBP
    reference = (
        "https://assets.publishing.service.gov.uk/media/6a181d7759fb7a60f827f436/Charges_guide_for_Northern_Ireland__2026-27.pdf",
        "https://www.gov.uk/government/publications/charges-for-controls-in-meat-premises",
    )

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_meat_controls_official_auxiliary_core_hours(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland meat official controls: official auxiliary core hours"
    documentation = (
        "Yearly core (Monday to Friday, standard hours) official control time "
        "of an official auxiliary (meat inspector or poultry meat inspector) at the firm's approved meat establishment in Northern "
        "Ireland. Leave at 0 if the establishment has any overtime, Saturday, "
        "Sunday or bank holiday hours, and supply the whole net charge in "
        "firm_ni_meat_controls_charge_supplied instead. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True

    reference = (
        "https://assets.publishing.service.gov.uk/media/6a181d7759fb7a60f827f436/Charges_guide_for_Northern_Ireland__2026-27.pdf",
        "https://www.gov.uk/government/publications/charges-for-controls-in-meat-premises",
    )

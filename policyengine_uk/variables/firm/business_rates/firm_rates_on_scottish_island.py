from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_rates_on_scottish_island(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's Scottish property is on an island or in a specified remote area"
    documentation = (
        "Whether the firm's property in Scotland is on an island (land "
        "surrounded by the sea, ignoring bridges) or in the specified parts "
        "of Cape Wrath, Knoydart or Scoraig. A qualifying retail, "
        "hospitality or leisure property there gets 100% relief instead of "
        "the mainland rates (SSI 2024/55; SSI 2026/69 reg 5). Defaults to "
        "false. Ignored outside Scotland."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ssi/2024/55/made",
        "https://www.legislation.gov.uk/ssi/2026/69/made",
    )

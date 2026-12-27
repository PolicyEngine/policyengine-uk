from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_wales_applies(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's Welsh accommodation is in a council area charging visitor levy"
    documentation = (
        "Whether the principal council in whose area the firm provides visitor "
        "accommodation has introduced the visitor levy for the stays in the "
        "model year (Visitor Accommodation (Register and Levy) Etc. (Wales) Act "
        "2025 s28, s48). Only Cardiff has, for stays from 1 April 2027 "
        "(providers account for it from 28 September 2026). Defaults to false."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = (
        "https://www.gov.wales/check-if-local-council-charges-visitor-levy-wales",
    )

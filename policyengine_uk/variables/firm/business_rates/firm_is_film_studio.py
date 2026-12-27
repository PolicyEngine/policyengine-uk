from policyengine_uk.model_api import *


class firm_is_film_studio(Variable):
    value_type = bool
    entity = Firm
    label = "Firm property is a film studio"
    documentation = (
        "Whether the firm's rated property is a film studio for film studios "
        "rates relief in England: valued by the Valuation Office Agency in a "
        "film studio category and used, or next to be used, for film or "
        "television production. As with firm_property_occupied, it covers "
        "all the firm's properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.gov.uk/guidance/business-rates-film-studio-relief-local-authority-guidance"

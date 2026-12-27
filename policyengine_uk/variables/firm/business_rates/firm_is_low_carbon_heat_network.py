from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_low_carbon_heat_network(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is a low-carbon heat network"
    documentation = (
        "Whether the firm's property in England is wholly or mainly used "
        "for a heat network that supplies thermal energy from a central "
        "source to other locations, from a low-carbon source (at least 50% "
        "renewable or waste heat, 75% cogeneration heat, or 75% of a "
        "combination), as heat networks rate relief requires. Applies to "
        "all the firm's properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2023/1247/made",
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
    )

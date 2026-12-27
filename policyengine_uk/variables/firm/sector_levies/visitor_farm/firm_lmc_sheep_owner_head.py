from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_lmc_sheep_owner_head(Variable):
    value_type = float
    entity = Firm
    label = (
        "Livestock and Meat Commission levy (Northern Ireland): sheep as owner (head)"
    )
    documentation = (
        "Number of sheep owned by the firm that were slaughtered, or sent out "
        "of Northern Ireland alive (the owner's levy, reg 2(1), (3)(b)), in the "
        "model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/nisr/2003/104/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2003/104/regulation/1/made",
    )

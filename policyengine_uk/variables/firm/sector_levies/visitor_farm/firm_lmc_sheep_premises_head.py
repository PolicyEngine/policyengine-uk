from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_lmc_sheep_premises_head(Variable):
    value_type = float
    entity = Firm
    label = "Livestock and Meat Commission levy (Northern Ireland): sheep slaughtered at the firm's premises (head)"
    documentation = (
        "Number of sheep slaughtered at premises the firm owns or occupies in "
        "Northern Ireland (the premises levy, reg 2(2), (4)(b)), in the model "
        "year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/nisr/2003/104/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2003/104/regulation/1/made",
    )

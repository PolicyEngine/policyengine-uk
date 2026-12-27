from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landfill_tonnes_standard_rate(Variable):
    value_type = float
    entity = Firm
    label = "Landfill tonnes at the standard rate"
    documentation = (
        "Tonnes of material in taxable disposals at the firm's landfill "
        "sites in the year that bear the landfill tax standard rate (Finance "
        "Act 1996 ss.40-42); the site operator is liable. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/ukpga/1996/8/section/42"

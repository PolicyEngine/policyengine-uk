from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landfill_tonnes_lower_rate(Variable):
    value_type = float
    entity = Firm
    label = "Landfill tonnes at the lower rate"
    documentation = (
        "Tonnes of qualifying material or qualifying fines in taxable "
        "disposals at the firm's landfill sites in the year, which bear the "
        "landfill tax lower rate (Finance Act 1996 s.42(2)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/ukpga/1996/8/section/42"

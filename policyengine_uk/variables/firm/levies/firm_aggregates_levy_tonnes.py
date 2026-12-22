from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_aggregates_levy_tonnes(Variable):
    value_type = float
    entity = Firm
    label = "Taxable aggregate tonnes"
    documentation = (
        "Tonnes of taxable aggregate the firm is responsible for subjecting "
        "to commercial exploitation in the year (Finance Act 2001 s.16), "
        "after the exemptions and net of relieved tonnage (HMRC's taxable "
        "tonnage less the tonnage it reports as relieved). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/ukpga/2001/9/section/16"

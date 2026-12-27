from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_tonnage_tax_managed_hundred_ton_days_band_3(Variable):
    value_type = float
    entity = Firm
    label = "Firm tonnage tax managed ship 100-ton days, between 10,000 and 25,000 tons"
    documentation = (
        "For a tonnage tax company, the sum over the qualifying ships it "
        "manages but does not operate of the number of 100-ton units of "
        "each ship's net tonnage that fall between 10,000 and 25,000 tons, "
        "times the days in the accounting period the ship was a qualifying "
        "ship of the company. Round each ship's net tonnage down to a "
        "multiple of 100 tons first (Finance Act 2000 Schedule 22 paragraph"
        " 4(1)). For example, a 30,000 net ton ship operated for 365 days "
        "gives 10 x 365, 90 x 365, 150 x 365 and 50 x 365 in bands 1 to 4. "
        "A jointly operated ship counts in proportion to the company's "
        "share (paragraph 5). Managed ships count only for tonnage tax "
        "elections made on or after 1 April 2024. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/22/paragraph/4"

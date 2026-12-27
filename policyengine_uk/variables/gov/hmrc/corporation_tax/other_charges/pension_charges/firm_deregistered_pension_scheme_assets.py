from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_deregistered_pension_scheme_assets(Variable):
    value_type = float
    entity = Firm
    label = "Firm de-registered pension scheme assets"
    documentation = (
        "Where the firm was the scheme administrator of a pension scheme "
        "whose registration HMRC withdrew in the year, the sums and the "
        "market value of the assets held for the scheme immediately before "
        "the withdrawal (Finance Act 2004 section 242). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/242"

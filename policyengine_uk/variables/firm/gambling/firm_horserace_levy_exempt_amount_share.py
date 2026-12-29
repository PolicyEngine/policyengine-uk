from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_horserace_levy_exempt_amount_share(Variable):
    value_type = float
    entity = Firm
    label = "Firm share of the horserace betting levy exempt amount"
    documentation = (
        "The share of the £500,000 horserace betting levy exempt amount "
        "allocated to the firm. A parent undertaking and its subsidiaries "
        "share one exempt amount, allocated between them as they think fit "
        "and notified to the Levy Board (Betting, Gaming and Lotteries Act "
        "1963 s.27D(3) and (4)). Defaults to 1, a firm outside such a group "
        "or one allocated the whole amount. Values are clipped to between 0 "
        "and 1."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 1
    reference = "https://www.legislation.gov.uk/ukpga/1963/2/section/27D"

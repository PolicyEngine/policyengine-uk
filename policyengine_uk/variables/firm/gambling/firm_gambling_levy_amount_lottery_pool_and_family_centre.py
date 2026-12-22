from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_gambling_levy_amount_lottery_pool_and_family_centre(Variable):
    value_type = float
    entity = Firm
    label = "Gambling levy leviable amount, lottery, pool betting and family centre licences"
    documentation = (
        "The firm's leviable amount for the statutory gambling levy in the "
        "levy period beginning 1 April of the year, under its family "
        "entertainment centre, gaming machine technical, lottery operating "
        "and pool betting operating licences (Gambling Levy Regulations 2025 "
        "reg 4(5)): for most of these licences, stakes and other amounts "
        "accruing directly, excluding VAT, less prizes and winnings (reg "
        "2(3)); for an external lottery manager, fees less prizes (reg 2(4));"
        " and for a society lottery, proceeds less prizes and the amount "
        "applied to the society's purposes (reg 2(5)). Great Britain only; "
        "the National Lottery is outside the levy. Only a holder of these "
        "licences supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/4/made",
    )

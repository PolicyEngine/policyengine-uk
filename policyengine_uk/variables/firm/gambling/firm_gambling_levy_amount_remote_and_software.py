from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_gambling_levy_amount_remote_and_software(Variable):
    value_type = float
    entity = Firm
    label = "Gambling levy leviable amount, remote and software licences"
    documentation = (
        "The firm's leviable amount for the statutory gambling levy in the "
        "levy period beginning 1 April of the year, under its gambling "
        "software (remote and non-remote), remote betting intermediary (other "
        "than trading room "
        "only), remote bingo, remote casino and remote general betting "
        "operating licences (Gambling Levy Regulations 2025 reg 4(2)): stakes"
        " and other amounts accruing directly, excluding VAT, less prizes and"
        " winnings (reg 2(3)), in effect gross gambling yield. Great Britain "
        "only; the National Lottery is outside the levy. Only a holder of "
        "these licences supplies it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2025/213/regulation/4/made",
    )

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_non_uk_bearer_instrument_transfers(Variable):
    value_type = float
    entity = Firm
    label = "Value of non-UK stock the firm transferred by bearer instrument at the lower rate"
    documentation = (
        "The market value of stock the firm transferred in the UK in the year "
        "by a deposit certificate for the stock of a single non-UK company, "
        "or by a bearer instrument by usage that a non-UK company issued, "
        "chargeable at 0.2% (Finance Act 1999 Sch 15 paras 2 and 5). Enter "
        "only transfers on which this firm bears the duty. Leave out what the "
        "Schedule exempts, such as non-sterling loans and stock, and stock "
        "exempt from duty on transfer (paras 12A to 17). Leave out transfers "
        "of an instrument issued before 1 January 2024 in the UK, or outside "
        "the UK by or for a UK company, if duty was chargeable when it was "
        "issued (Finance Act 2024 Sch 11 para 28). Do not enter the same "
        "transfer in firm_chargeable_share_purchases. Negative values count "
        "as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/15/paragraph/2",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/15/paragraph/17",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/15/paragraph/23",
        "https://www.legislation.gov.uk/ukpga/2024/3/schedule/11/paragraph/28",
    )

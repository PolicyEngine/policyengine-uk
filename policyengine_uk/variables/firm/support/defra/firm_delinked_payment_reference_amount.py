from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_delinked_payment_reference_amount(Variable):
    value_type = float
    entity = Firm
    label = "Delinked payments reference amount"
    documentation = (
        "The firm's delinked payments reference amount set by the Rural "
        "Payments Agency: the average of its Basic Payment Scheme payments "
        "for the 2020 to 2022 scheme years, divided by 3 even if a year is "
        "missing. Read by firm_delinked_payment_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/delinked-payments-replacing-the-basic-payment-scheme"

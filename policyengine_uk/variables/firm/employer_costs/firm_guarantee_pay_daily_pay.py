from policyengine_uk.model_api import *


class firm_guarantee_pay_daily_pay(Variable):
    value_type = float
    entity = Firm
    label = "Average guarantee payment due per workless day before the limit"
    documentation = (
        "Average guarantee payment per workless day before the daily limit: normal "
        "working hours on the day times the guaranteed hourly rate (ERA 1996 s.30). "
        "firm_guarantee_pay caps it at the daily limit for the firm's region. "
        "Contractual pay for the day counts towards it (s.32). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/30",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/31",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/32",
    )

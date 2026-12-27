from policyengine_uk.model_api import *


class firm_notice_weekly_pay(Variable):
    value_type = float
    entity = Firm
    label = "Average week's pay of employees given notice"
    documentation = (
        "Average gross week's pay of firm_notice_leavers. The limit in ERA 1996 s.227 "
        "does not apply to pay during notice (ss.88 and 89), so supply the uncapped "
        "amount. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/88",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/89",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/227",
    )

from policyengine_uk.model_api import *


class firm_redundancy_weekly_pay(Variable):
    value_type = float
    entity = Firm
    label = "Average week's pay of employees made redundant"
    documentation = (
        "Average gross week's pay of the firm's redundant employees, worked out under "
        "ERA 1996 ss.221 to 229, before the limit in s.227(1). Supply the uncapped "
        "amount: firm_statutory_redundancy_pay applies the limit for the firm's "
        "region (Great Britain or Northern Ireland), and firm_redundancy_time_off_pay "
        "uses it uncapped, as s.227 does not apply to time off. The model caps one "
        "average week's pay for the whole firm, not each employee's. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/221",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/227",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/23",
    )

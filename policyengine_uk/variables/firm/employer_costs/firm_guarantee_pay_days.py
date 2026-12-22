from policyengine_uk.model_api import *


class firm_guarantee_pay_days(Variable):
    value_type = float
    entity = Firm
    label = "Workless days for which the firm owes guarantee pay"
    documentation = (
        "Workless days in the year for which the firm owes guarantee payments, summed "
        "over employees (ERA 1996 ss.28 and 29; Employment Rights (Northern Ireland) "
        "Order 1996 Art. 63). Each employee is entitled for at most their normal "
        "working days in a week, up to 5, in any period of 3 months (s.31(2) to (4)); "
        "the model does not apply that cap, so supply days that respect it. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "day"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/28",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/29",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/31",
        "https://www.legislation.gov.uk/nisi/1996/1919/article/63",
    )

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sdil_credit_litres_lower_rate(Variable):
    value_type = float
    entity = Firm
    label = "Soft drinks levy credit litres at the lower rate"
    documentation = (
        "Litres of chargeable soft drinks with at least 5 but less than 8 grams of sugar per 100 millilitres, on which the firm was "
        "charged the levy at the lower rate, that it claims a credit for in "
        "the year because they were exported from the United Kingdom by it or "
        "another person (Cases 1 and 2), or were lost or destroyed (Case 3) "
        "(Finance Act 2017 s.39; The Soft Drinks Industry Levy Regulations "
        "2018 reg.15). These litres stay in firm_sdil_litres_lower_rate, "
        "which counts every litre packaged or imported. Read only by "
        "firm_sdil_credit. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2017/10/section/39",
        "https://www.legislation.gov.uk/uksi/2018/41/part/6",
    )

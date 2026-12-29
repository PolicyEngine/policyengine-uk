from policyengine_uk.model_api import *


class social_security_income(Variable):
    value_type = float
    entity = Person
    label = "Income from social security for tax purposes"
    definition_period = YEAR
    reference = "Income Tax (Earnings and Pensions) Act 2003 s. 1(1)(b)"
    unit = GBP

    adds = [
        "state_pension",
        "incapacity_benefit",
        "jsa_contrib",
        "esa_contrib_reported_or_calculated",
        "carers_allowance",
        "carer_support_payment",
        "scottish_carer_supplement",
        # ITEPA 2003 ss.658(4), 660(1) Table A and 661(1), as amended by
        # Finance Act 2019 s.12.
        "carers_allowance_supplement",
        # ITEPA 2003 s.577(1).
        "widowed_parents_allowance",
    ]

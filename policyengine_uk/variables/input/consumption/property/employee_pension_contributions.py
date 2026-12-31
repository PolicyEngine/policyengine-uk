from policyengine_uk.model_api import *


class employee_pension_contributions(Variable):
    label = "employee pension contributions"
    documentation = (
        "Enter net pay scheme contributions here. For workplace schemes with "
        "relief at source, use personal_pension_contributions instead. This input "
        "includes reported net pay contributions plus any explicitly "
        "supplied legacy return to ordinary pay/member payments. The "
        "NIC-only salary-sacrifice excess is not a member contribution."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "employee_pension_contributions_reported",
        "salary_sacrifice_returned_to_income",
    ]

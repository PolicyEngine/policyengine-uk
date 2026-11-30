from policyengine_uk.model_api import *


class pension_credit_entitlement(Variable):
    label = "Pension Credit entitlement"
    documentation = (
        "The annual sum of Guarantee Credit and Savings Credit for an eligible "
        "benefit unit, before take-up and the income-related ESA payment check."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2002/16/section/1"
    defined_for = "is_pension_credit_eligible"
    adds = ["guarantee_credit", "savings_credit"]

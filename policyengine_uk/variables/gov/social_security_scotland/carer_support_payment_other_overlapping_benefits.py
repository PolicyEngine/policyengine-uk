from policyengine_uk.model_api import *


class carer_support_payment_other_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Other payments that overlap with Carer Support Payment"
    documentation = (
        "Supply the annual total of these payments where received: "
        "Unemployability Supplement paid with Industrial Injuries Disablement "
        "Benefit or War Pension, Widow’s Allowance, Widow’s Benefit, Widowed "
        "Mother’s Allowance and Widow’s Pension excluding additional pension, "
        "Bereavement Allowance, Industrial Death Benefit and qualifying "
        "Training Allowance under regulation 16. Other overlapping benefits "
        "have their own inputs."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

from policyengine_uk.model_api import *


class other_carer_support_payment_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Other benefits that overlap with Carer Support Payment"
    documentation = (
        "Supply the annual total of qualifying payments. Include Unemployability "
        "Supplement paid with Industrial Injuries Disablement Benefit or War "
        "Pension, Widow's Allowance, Widow's Benefit, Widowed Mother's Allowance, "
        "Widow's Pension, Bereavement Allowance, Industrial Death Benefit and "
        "Training Allowance as defined in regulation 16. "
        "Exclude additional pension from each widow's benefit. "
        "This input is used for the CSP deduction."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

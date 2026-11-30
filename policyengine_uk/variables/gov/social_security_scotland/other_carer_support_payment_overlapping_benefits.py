from policyengine_uk.model_api import *


class other_carer_support_payment_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Other benefits that overlap with Carer Support Payment"
    documentation = (
        "Annual total paid of Unemployability Supplement paid with Industrial "
        "Injuries Disablement Benefit or War Pension, Widow's Allowance, "
        "Widow's Benefit, Widowed Mother's Allowance and Widow's Pension "
        "excluding additional pension, Bereavement Allowance, Industrial "
        "Death Benefit and Training Allowance, as defined for the Carer "
        "Support Payment overlap in regulation 16."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

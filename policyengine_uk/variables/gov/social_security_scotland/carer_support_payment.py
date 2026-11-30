from policyengine_uk.model_api import *


class carer_support_payment(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment"
    documentation = (
        "The annual Carer Support Payment component of Carer Support. The "
        "model subtracts the sum of its overlapping-benefit inputs from the "
        "amount before the reduction and floors the result at £0. Regulation "
        "16(2) applies that reduction for each award week. Annual netting "
        "matches the weekly rule for constant amounts paid throughout the "
        "year. It can understate payment when the weekly overlap is above "
        "the carer rate in some weeks and below it in others. "
        "Scottish Carer Supplement, introduced on 15 March 2026, is a "
        "separate component."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/section/28",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2025/340/made",
    )

    def formula(person, period, parameters):
        pre_overlap = person("carer_support_payment_pre_overlap", period)
        overlapping = person("carer_support_payment_overlapping_benefits", period)
        return max_(pre_overlap - overlapping, 0)

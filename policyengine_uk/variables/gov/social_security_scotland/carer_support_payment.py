from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.social_security_scotland._carer_award_weeks import (
    carer_award_weeks,
)


class carer_support_payment(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment"
    documentation = (
        "The annual Carer Support Payment component of Carer Support. The "
        "model applies the regulation 16(2) deduction and £0 floor to each "
        "award week when the underlying award and overlap are both supplied "
        "for each reported week. When either amount is missing for a "
        "reported week, or no weeks are reported, it subtracts annual "
        "amounts and floors the result at £0. Annual netting can understate "
        "payment when the overlap exceeds the carer rate in some weeks "
        "and falls below it in others. Scottish Carer Supplement is a "
        "separate component from 15 March 2026. The annual baseline first "
        "pays it in 2026–27."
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
        annual_payment = max_(pre_overlap - overlapping, 0)
        weeks = carer_award_weeks(person, period)
        if weeks is None:
            return annual_payment
        return where(weeks.has_schedule, weeks.payment, annual_payment)

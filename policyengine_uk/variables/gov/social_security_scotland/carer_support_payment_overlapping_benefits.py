from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.social_security_scotland._carer_award_weeks import (
    carer_award_weeks,
)


class carer_support_payment_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Total benefits that overlap with Carer Support Payment"
    documentation = (
        "The annual sum of the modelled benefits listed in regulation 16(3) "
        "that reduce Carer Support Payment under regulation 16(2). The model "
        "sums supplied overlapping benefits when paired award-week inputs "
        "are available. With annual inputs, it counts the whole Widowed "
        "Parent's Allowance because "
        "it does not identify the additional pension that regulation "
        "16(3)(e) excludes."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

    def formula(person, period, parameters):
        csp = parameters(period).gov.social_security_scotland.carer_support_payment
        benefits = csp.overlapping_benefits
        annual_overlap = add(person, period, benefits) if benefits else 0
        weeks = carer_award_weeks(person, period)
        if weeks is None:
            return annual_overlap
        return where(weeks.has_schedule, weeks.overlap, annual_overlap)

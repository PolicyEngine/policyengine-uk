from policyengine_uk.model_api import *


class firm_wales_childcare_offer_income(Variable):
    value_type = float
    entity = Firm
    label = "Childcare Offer for Wales payments received"
    documentation = (
        "Payments the firm received in the year for funded Childcare Offer "
        "for Wales hours, at the national rate "
        "(gov.welsh_government.childcare_offer.hourly_rate: £6.40 from 7 "
        "April 2025, £6.67 from 6 April 2026). Formula: "
        "firm_wales_childcare_offer_hours times the rate. Revenue for a "
        "service sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.wales/written-statement-childcare-offer-rate-review"

    def formula(firm, period, parameters):
        rate = parameters(period).gov.welsh_government.childcare_offer.hourly_rate
        return max_(firm("firm_wales_childcare_offer_hours", period), 0) * rate

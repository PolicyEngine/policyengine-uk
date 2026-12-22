from policyengine_uk.model_api import *


class firm_nhs_nursing_care_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS-funded nursing care received (England)"
    documentation = (
        "NHS-funded nursing care the firm received in the year as a care "
        "home in England. Formula: standard resident-weeks times the "
        "standard weekly rate (£254.06, then £267.68) plus higher resident- "
        "weeks times the higher rate (£349.50, then £368.24). Council fees "
        "for the same residents exclude this payment, so the two do not "
        "overlap. Revenue for a service sold to the state, not support: a "
        "term of the firm_public_service_income memo, which is in no total."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/news/better-community-care-thanks-to-nursing-funding-boost"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dhsc.nursing_care
        return (
            max_(firm("firm_nursing_care_resident_weeks", period), 0)
            * p.standard_weekly_rate
            + max_(firm("firm_nursing_care_resident_weeks_higher", period), 0)
            * p.higher_weekly_rate
        )

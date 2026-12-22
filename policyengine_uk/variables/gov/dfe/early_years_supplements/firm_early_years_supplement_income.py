from policyengine_uk.model_api import *


class firm_early_years_supplement_income(Variable):
    value_type = float
    entity = Firm
    label = "Early years pupil premium and disability access fund received"
    documentation = (
        "The early years pupil premium and disability access fund the firm "
        "received in the year as an early years provider in England, at the "
        "national minimum rates. Formula: firm_eypp_hours, limited to 570 "
        "per eligible child, times the hourly rate (£1.00 in 2025-26, £1.15 "
        "in 2026-27), plus firm_daf_children times the yearly rate (£938, "
        "then £975). Councils may pay more, so this is a lower bound. "
        "Revenue for a service sold to the state, not support: a term of "
        "the firm_public_service_income memo, which is in no total."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/early-years-funding-2026-to-2027/early-years-entitlements-local-authority-funding-operational-guide-2026-to-2027"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dfe.early_years_supplements
        hours = min_(
            max_(firm("firm_eypp_hours", period), 0),
            max_(firm("firm_eypp_children", period), 0) * p.eypp_max_hours,
        )
        return (
            hours * p.eypp_hourly_rate
            + max_(firm("firm_daf_children", period), 0) * p.daf_rate
        )

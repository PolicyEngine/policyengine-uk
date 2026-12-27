from policyengine_uk.model_api import *


class firm_accommodation_offset_adjustment(Variable):
    value_type = float
    entity = Firm
    label = "Accommodation offset adjustment to pay counted for the minimum wage (memo)"
    documentation = (
        "How living accommodation changes the pay that counts for the "
        "national minimum wage (National Minimum Wage Regulations 2015 "
        "reg 16): plus the daily accommodation offset for each day of free "
        "accommodation, minus the part of each day's charge above the "
        "offset. A positive value raises countable pay. A memo: it is in no "
        "total and does not change firm_minimum_wage_cost, which has four age "
        "blocks that a firm-level figure cannot be shared between. Enter "
        "firm_low_paid_*_paybill as pay that counts for the minimum wage after "
        "this adjustment. The offset is confirmed from 1 April 2022, so years "
        "before then give 0. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/621/regulation/16",
        "https://www.gov.uk/national-minimum-wage-accommodation",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.minimum_wage.accommodation_offset
        days_charged = max_(firm("firm_accommodation_days_charged", period), 0)
        daily_charge = max_(firm("firm_accommodation_daily_charge", period), 0)
        days_free = max_(firm("firm_accommodation_days_free", period), 0)
        charge_above_offset = max_(daily_charge - p.daily, 0)
        return p.in_effect * (days_free * p.daily - days_charged * charge_above_offset)

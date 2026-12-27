from policyengine_uk.model_api import *


class firm_zero_emission_goods_vehicle_first_year_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm first-year allowance on zero-emission goods vehicles"
    documentation = (
        "100% first-year allowance on new zero-emission goods vehicles "
        "(section 45DA of the Capital Allowances Act 2001), for expenditure "
        "incurred from 1 April 2010 to 31 March 2025 for corporation tax (5 "
        "April 2025 for income tax). Each firm's year runs April to March, so "
        "the allowance ends from 2025-26. The EUR 85 million limit per "
        "undertaking (section 212T) is not applied. A claim for less than the "
        "full allowance is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45DA",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.capital_allowances.other
        spend = max_(firm("firm_capex_zero_emission_goods_vehicles", period), 0)
        return p.zero_emission_goods_vehicle_rate * spend

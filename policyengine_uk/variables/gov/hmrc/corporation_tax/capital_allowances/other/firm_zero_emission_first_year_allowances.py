from policyengine_uk.model_api import *


class firm_zero_emission_first_year_allowances(Variable):
    value_type = float
    entity = Firm
    label = "Firm first-year allowances on zero-emission cars and chargepoints"
    documentation = (
        "100% first-year allowances on new zero-emission cars (section 45D of "
        "the Capital Allowances Act 2001) and electric vehicle chargepoints "
        "(section 45EA), for expenditure incurred by 31 March 2027 for "
        "corporation tax (5 April 2027 for income tax). Each firm's year runs "
        "April to March, so the allowance ends from 2027-28. The 100% "
        "allowances on zero-emission goods vehicles (section 45DA) and gas "
        "refuelling stations (section 45E) ended on 31 March 2025; they are "
        "firm_zero_emission_goods_vehicle_first_year_allowance and "
        "firm_gas_refuelling_station_first_year_allowance. A claim for less than the full allowance is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45D",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45EA",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.capital_allowances.other
        cars = max_(firm("firm_capex_zero_emission_cars", period), 0)
        chargepoints = max_(firm("firm_capex_ev_chargepoints", period), 0)
        return p.zero_emission_car_rate * cars + p.ev_chargepoint_rate * chargepoints

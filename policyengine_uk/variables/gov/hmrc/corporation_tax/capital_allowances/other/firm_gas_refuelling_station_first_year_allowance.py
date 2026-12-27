from policyengine_uk.model_api import *


class firm_gas_refuelling_station_first_year_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm first-year allowance on gas refuelling station plant"
    documentation = (
        "100% first-year allowance on new plant and machinery for gas "
        "refuelling stations (section 45E of the Capital Allowances Act "
        "2001), for expenditure incurred from 17 April 2002 to 31 March "
        "2025. Each firm's year runs April to March, so the allowance ends "
        "from 2025-26. A claim for less than the full allowance is not "
        "modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45E",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.capital_allowances.other
        spend = max_(firm("firm_capex_gas_refuelling_stations", period), 0)
        return p.gas_refuelling_station_rate * spend

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class carbon_price_support(Variable):
    value_type = float
    entity = Firm
    label = "Carbon price support"
    documentation = (
        "Climate change levy at the carbon price support rates on fossil fuel "
        "used to generate electricity: the firm's gas kilowatt hours, LPG "
        "kilograms and coal gigajoules arriving at its generating stations "
        "(Finance Act 2000 Sch. 6 para. 42A(3)). The station owner or "
        "operator makes a deemed supply to itself and is liable (paras. 24A "
        "and 24B), so this is a term of firm_tax and firm_only_tax. The "
        "deemed supply is of fuel arriving at a site in Great Britain, so a "
        "firm whose firm_region is Northern Ireland pays none. Charged from 1 "
        "April 2013. The government will remove the rates from 1 April 2028, "
        "as confirmed at Budget 2026; that is not yet law. Rates are read at 30 April, so the rates from 1 April "
        "apply to the whole year. Carbon price support on oils, charged "
        "through fuel duty by keeping back a carbon price support amount "
        "from the relief for oil used to generate electricity in Great "
        "Britain (from 1 April 2013; HMRC Excise Notice 175), is not "
        "modelled. Fuel for small generating stations and stand-by "
        "generators (paras. 24A(1)(d) and 24B(1)(c)) is left out of the "
        "inputs. Fuel for a combined heat and power station counts only so "
        "far as it is referable to electricity not covered by para. "
        "24B(2A). Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/24A",
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/24B",
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42A",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.climate_change_levy.carbon_price_support
        region = firm("firm_region", period)
        excluded = (region == region.possible_values.NORTHERN_IRELAND) & (
            not p.charged_in.northern_ireland
        )
        gas = max_(firm("firm_cps_gas_kwh", period), 0)
        lpg = max_(firm("firm_cps_lpg_kg", period), 0)
        coal = max_(firm("firm_cps_coal_gj", period), 0)
        levy = gas * p.rate.gas + lpg * p.rate.lpg + coal * p.rate.coal
        return where(excluded, 0, levy)

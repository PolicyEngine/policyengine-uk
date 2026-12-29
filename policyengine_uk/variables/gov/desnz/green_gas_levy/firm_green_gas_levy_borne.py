from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import days_in_levy_year, in_northern_ireland


class firm_green_gas_levy_borne(Variable):
    value_type = float
    entity = Firm
    label = "Green Gas Levy borne by the firm"
    documentation = (
        "The Green Gas Levy in the price of the gas the firm buys: its gas "
        "meter points (firm_gas_meter_points) times gov.desnz.green_gas_levy.rate "
        "per meter point per day times the days in the levy year from 1 April "
        "(366 in 2023-24 and 2027-28), counted from "
        "gov.desnz.green_gas_levy.first_day, 30 November 2021. The supplier is liable (Green Gas "
        "Support Scheme Regulations 2021 regs. 38 to 40) and the firm bears it "
        "through its bill. Great Britain only: 0 in Northern Ireland. Years "
        "after 2027-28 carry the 2027-28 rate forward. The days of 2021-22 are "
        "charged in that year, though suppliers paid for them in 2022-23 (reg. "
        "40(1)(b)(i)). The £50 de minimis (reg. 43A) "
        "applies to a supplier's payments, not to a customer's bill. Negative "
        "inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2021/1335/regulation/39",
        "https://www.legislation.gov.uk/uksi/2021/1335/regulation/40",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.green_gas_levy
        meters = max_(firm("firm_gas_meter_points", period), 0)
        levy = meters * p.rate * days_in_levy_year(period, p.first_day)
        return where(in_northern_ireland(firm, period), 0, levy)

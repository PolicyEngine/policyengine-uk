from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import days_in_levy_year, in_northern_ireland


class firm_supplier_obligation_green_gas_levy(Variable):
    value_type = float
    entity = Firm
    label = "Green Gas Levy owed by the firm as a licensed gas supplier (memo)"
    documentation = (
        "Memo only: the Green Gas Levy of a licensed fossil fuel gas supplier, "
        "the meter points it serves (firm_gas_meter_points_served) times "
        "gov.desnz.green_gas_levy.rate per meter point per day times the days "
        "in the levy year from gov.desnz.green_gas_levy.first_day. The customers bear the same pounds "
        "(firm_green_gas_levy_borne for firms), so this is never a term of "
        "firm_tax, firm_borne_tax or any other total: each pound is counted "
        "once, where it is borne. Not modelled: the exemption for a supplier "
        "whose gas is at least 95% certified biomethane (reg. 38(2)) and the "
        "£50 de minimis (reg. 43A). 0 in Northern Ireland."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2021/1335/regulation/38",
        "https://www.legislation.gov.uk/uksi/2021/1335/regulation/40",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.green_gas_levy
        meters = max_(firm("firm_gas_meter_points_served", period), 0)
        levy = meters * p.rate * days_in_levy_year(period, p.first_day)
        return where(in_northern_ireland(firm, period), 0, levy)

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import in_northern_ireland


class firm_supplier_obligation_capacity_market_settlement_costs_levy(Variable):
    value_type = float
    entity = Firm
    label = "Capacity Market settlement costs levy owed by the firm as a licensed supplier (memo)"
    documentation = (
        "Memo only: the levy a licensed electricity supplier in Great Britain "
        "owes the Electricity Settlements Company towards its running costs, "
        "its supplied share "
        "(firm_capacity_market_settlement_costs_levy_share) of the total the "
        "law sets for all suppliers "
        "(gov.desnz.capacity_market.settlement_costs_levy.total). It is the "
        "sum after the yearly revision and before any refund of money the "
        "company did not spend. It is separate from the Capacity Market "
        "supplier charge, which pays for the capacity itself and which "
        "customers bear in firm_capacity_market_charge_borne. Suppliers may "
        "pass this levy on in their prices, so, like the other "
        "firm_supplier_obligation_ lines, it is never a term of firm_tax, "
        "firm_borne_tax or any other total. 0 in Northern Ireland and before "
        "2015-16."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/3354/regulation/9",
        "https://www.legislation.gov.uk/uksi/2014/3354/schedule/1",
    )

    def formula(firm, period, parameters):
        total = parameters(period).gov.desnz.capacity_market.settlement_costs_levy.total
        share = clip(
            firm("firm_capacity_market_settlement_costs_levy_share", period), 0, 1
        )
        return where(in_northern_ireland(firm, period), 0, share * total)

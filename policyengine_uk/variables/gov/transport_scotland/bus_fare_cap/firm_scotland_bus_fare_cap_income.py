from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

GROUPS = ("standard", "orkney_western_isles", "shetland_council_services")


class firm_scotland_bus_fare_cap_income(Variable):
    value_type = float
    entity = Firm
    label = "Scottish £2 bus fare cap reimbursement received by the firm"
    documentation = (
        "What Transport Scotland pays participating bus operators, from "
        "Exchequer funds under a grant agreement, for fare income forgone "
        "under the Scottish £2 bus fare cap (Highlands and Islands, and "
        "Strathclyde). It replaces fare income on the passenger's behalf, "
        "so it is revenue, not support: it belongs in the "
        "firm_public_service_income memo, not in firm_support_received. "
        "Formula, under gov.transport_scotland.bus_fare_cap, for each of "
        "three rate groups: capped journeys "
        "(firm_scotland_fare_cap_journeys_<group>) times the average normal "
        "fare (firm_scotland_fare_cap_average_fare_<group>) less the £2 "
        "cap, floored at 0, times the group's reimbursement rate: 90% "
        "(standard, including Strathclyde), 95% (Orkney and the Western "
        "Isles) or 98% (council-run services in Shetland). Using an average "
        "fare equals the sum over journeys only if every journey counted has "
        "a normal fare above £2. Rates are published for 2026-27; earlier "
        "years give 0, and 2027-28 on carry the 2026-27 rates forward, not "
        "a forecast. Not modelled: the £4 cap on journeys crossing both "
        "areas, and any budget limit. Negative inputs count as 0. The "
        "income is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.transport.gov.scot/public-transport/buses/2-bus-fare-cap/"

    def formula(firm, period, parameters):
        p = parameters(period).gov.transport_scotland.bus_fare_cap
        total = 0
        for group in GROUPS:
            journeys = max_(firm(f"firm_scotland_fare_cap_journeys_{group}", period), 0)
            fare = max_(firm(f"firm_scotland_fare_cap_average_fare_{group}", period), 0)
            gap = max_(fare - p.fare_cap, 0)
            total = total + journeys * gap * getattr(p.reimbursement_rate, group)
        return total

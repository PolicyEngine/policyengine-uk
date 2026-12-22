from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_network_support_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Network Support Grant received by the firm"
    documentation = (
        "Network Support Grant for local bus and community transport "
        "services in Scotland, which Transport Scotland pays from Exchequer "
        "funds. Formula, under gov.transport_scotland.network_support_grant: "
        "live km (firm_nsg_live_km) times the base rate (14.4p), plus the "
        "temporary fuel uplift from 1 April to 30 June 2026 only: live km in "
        "that period for opted-in operators (firm_nsg_uplift_live_km, at "
        "most firm_nsg_live_km) times 2.2p, plus live km in four-weekly "
        "periods with average fuel cost above 130p a litre "
        "(firm_nsg_targeted_uplift_live_km, at most the uplift km) times "
        "7.2p. The uplift rates are 0 outside 2026-27. The base rate is "
        "verified for 2025-26 and 2026-27 and carried forward, not a "
        "forecast. Not modelled: the fuel cost test itself (supply the "
        "qualifying km), the conditions on service levels and fares, and "
        "Fair Work First. The receipt is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.transport.gov.scot/public-transport/buses/network-support-grant/",
        "https://www.transport.gov.scot/public-transport/buses/network-support-grant-uplift/",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.transport_scotland.network_support_grant
        live_km = max_(firm("firm_nsg_live_km", period), 0)
        uplift_km = min_(max_(firm("firm_nsg_uplift_live_km", period), 0), live_km)
        targeted_km = min_(
            max_(firm("firm_nsg_targeted_uplift_live_km", period), 0), uplift_km
        )
        return (
            live_km * p.base_rate_per_live_km
            + uplift_km * p.universal_uplift_rate_per_live_km
            + targeted_km * p.targeted_uplift_rate_per_live_km
        )

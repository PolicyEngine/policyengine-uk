from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_air_discount_scheme_income(Variable):
    value_type = float
    entity = Firm
    label = "Air Discount Scheme payments received by the firm"
    documentation = (
        "What Transport Scotland pays airlines, from Exchequer funds, under "
        "the Air Discount Scheme: residents of Caithness and parts of "
        "Sutherland, Colonsay, Islay, Jura, Orkney, Shetland and the Western "
        "Isles, and students from those areas, pay half the core fare and "
        "the state pays the other half to the airline (Loganair received "
        "£14.17m in 2025-26). The state pays part of the fare on the "
        "passenger's behalf, so this is revenue, not support: it belongs in "
        "the firm_public_service_income memo, not in firm_support_received. "
        "Formula: gov.transport_scotland.air_discount_scheme.discount_rate "
        "(50%) times the core fares before discount on eligible trips "
        "(firm_air_discount_scheme_core_fares, floored at 0). The rate is "
        "verified for 2025-26 and 2026-27; years before give 0, and 2027-28 "
        "on carry the rate forward, not a forecast, although the scheme is "
        "renewed only to 31 March 2027 so far. Not modelled: route and "
        "passenger eligibility (enter eligible core fares only). The income "
        "is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.transport.gov.scot/public-transport/air-travel/air-discount-scheme/",
        "https://www.transport.gov.scot/news/air-discount-scheme-extended-2/",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.transport_scotland.air_discount_scheme.discount_rate
        return rate * max_(firm("firm_air_discount_scheme_core_fares", period), 0)

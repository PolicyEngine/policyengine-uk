from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_adt_passengers_domestic_premium(Variable):
    value_type = float
    entity = Firm
    label = "Scottish air departure tax chargeable passengers, domestic, premium rate"
    documentation = (
        "Chargeable passengers (Air Departure Tax (Scotland) Act 2017 s.2) the "
        "firm carried as aircraft operator in the year on chargeable aircraft "
        "(s.8) on flights beginning at an airport in Scotland, with a final "
        "destination in the domestic band (flights from Scotland to the rest of "
        "the United Kingdom), travelling in any other class on an aircraft that "
        "is not a special category aircraft (s.16(3)(b)(ii)). The bands are "
        "Revenue Scotland's, announced, not yet law until regulations under "
        "s.17(1) set them. Revenue Scotland's page describes the domestic band "
        "as flights from Scotland to the rest of the United Kingdom and does "
        "not say which band covers a final destination in Scotland, so leave "
        "out passengers on such flights until regulations set the bands. "
        "Chargeable passengers only (ss.2-10): leave out people working during "
        "the flight (s.2(2)) or not carried for reward (s.3); children under 2 "
        "without a seat (s.4(a)); passengers on the second and later connected "
        "flights (s.5); NATO passengers (s.6); and passengers on public service "
        "obligation, military, emergency, training or research flights (ss.9, "
        "10). Children under 16 and Highlands and Islands passengers are "
        "chargeable in this class. Supply them from 2027-28 only, and only from "
        "the day air passenger duty stops applying in Scotland (Scotland Act "
        "2016 s.17(7)); until then these passengers stay in "
        "firm_apd_passengers_domestic_standard, never in both. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2017/2/section/2",
        "https://www.legislation.gov.uk/asp/2017/2/section/4",
        "https://www.legislation.gov.uk/asp/2017/2/section/16",
        "https://revenue.scot/taxes/air-departure-tax/air-departure-tax-rates-bands",
    )

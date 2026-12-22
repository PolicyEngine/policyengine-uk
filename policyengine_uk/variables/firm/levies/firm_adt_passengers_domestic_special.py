from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_adt_passengers_domestic_special(Variable):
    value_type = float
    entity = Firm
    label = "Scottish air departure tax chargeable passengers, domestic, special rate"
    documentation = (
        "Chargeable passengers (Air Departure Tax (Scotland) Act 2017 s.2) the "
        "firm carried as aircraft operator in the year on chargeable aircraft "
        "(s.8) on flights beginning at an airport in Scotland, with a final "
        "destination in the domestic band (a final destination in the United "
        "Kingdom, Scotland included), carried on a special category aircraft, "
        "of 20 tonnes or more maximum take-off weight seating no more than 18 "
        "passengers (s.16(3)(a), (6)), whatever the class. The Scottish "
        "Government has announced, not yet law, that from 1 April 2027 the "
        "special rate will follow the UK's wider definition of private and "
        "business jets: private, non-scheduled flights on aircraft over 5.7 "
        "tonnes (Scottish Budget 2027-28, chapter 2). The bands are Revenue "
        "Scotland's, announced, not yet law until regulations under s.17(1) "
        "set them. Chargeable passengers only (ss.2-10): leave out people "
        "working during the flight (s.2(2)) or not carried for reward (s.3); "
        "children under 2 without a seat (s.4(a)); children under 16 with "
        "standard class travel on every flight (s.4(b)); passengers on the "
        "second and later connected flights (s.5); NATO passengers (s.6); and "
        "passengers on public service obligation, military, emergency, "
        "training or research flights (ss.9, 10). The Highlands and Islands "
        "exemption (s.7A) does not cover special category aircraft. Supply "
        "them from 2027-28 only, and only from the day air passenger duty "
        "stops applying in Scotland (Scotland Act 2016 s.17(7)); until then "
        "these passengers stay in firm_apd_passengers_domestic_higher, never "
        "in both. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2017/2/section/2",
        "https://www.legislation.gov.uk/asp/2017/2/section/4",
        "https://www.legislation.gov.uk/asp/2017/2/section/16",
        "https://revenue.scot/taxes/air-departure-tax/air-departure-tax-rates-bands",
    )

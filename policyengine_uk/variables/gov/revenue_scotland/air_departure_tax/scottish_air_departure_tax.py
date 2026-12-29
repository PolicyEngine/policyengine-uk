from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = ("domestic", "band_a", "band_b", "band_c")
RATES = ("standard", "premium", "special")


class scottish_air_departure_tax(Variable):
    value_type = float
    entity = Firm
    label = "Scottish air departure tax"
    documentation = (
        "Scottish air departure tax on the chargeable passengers the firm "
        "carries as aircraft operator on flights that begin at an airport in "
        "Scotland, which the operator pays (Air Departure Tax (Scotland) Act "
        "2017 ss.1, 19): each firm_adt_passengers_<band>_<rate> input times "
        "its rate per passenger (s.16). The band follows the final "
        "destination: domestic (anywhere in the United Kingdom, Scotland "
        "included), band A (up to 2,000 miles from London), band B (2,001 to "
        "5,500 miles) and band C (further). The rate follows the class: the "
        "standard rate for standard class travel on every flight, the premium "
        "rate for any other class, and the special rate on aircraft of 20 "
        "tonnes or more seating no more than 18 passengers (s.16(6)); the "
        "Scottish Government has announced, not yet law, that from 1 April "
        "2027 it will follow the UK's wider definition of private and business "
        "jets (private, non-scheduled flights on aircraft over 5.7 tonnes). "
        "These are air passenger duty's reduced, standard and higher rates "
        "under other names, and the 2027-28 amounts equal air passenger "
        "duty's. The rates are the tax's own parameters, so a reform to air "
        "passenger duty does not move it. The Scottish Ministers set the bands "
        "and amounts by regulations under s.17(1); none were made by 22 "
        "December 2026, so every rate is announced, not yet law (Revenue "
        "Scotland). Rates change on 1 April and are read at 30 April, so the "
        "rates from 1 April apply to the whole year. The 2028-29 special rates "
        "include the announced private jet supplement; there is no separate "
        "supplement. The tax is modelled from 2027-28: the Scottish Government "
        "and Revenue Scotland have announced that it replaces air passenger "
        "duty in Scotland from 1 April 2027, and years before give 0. A "
        "passenger departing an airport in Scotland goes in the air departure "
        "tax inputs from the day air passenger duty stops applying there, and "
        "in the air passenger duty inputs until then, never both. That day has "
        "effect only once the Treasury appoint it by regulations (Scotland Act "
        "2016 s.17(7)); none were found on 22 December 2026. The model takes 1 "
        "April 2027, as announced; if the day is later, these rates start on "
        "it and those passengers stay in the air passenger duty inputs until "
        "it. Operators file quarterly returns. Negative inputs count as 0. Not "
        "modelled: the exemptions (ss.2-7A, 9-10; inputs are chargeable "
        "passengers), including the Highlands and Islands exemption in s.7A, "
        "which differs from air passenger duty's."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/asp/2017/2/section/1",
        "https://www.legislation.gov.uk/asp/2017/2/section/16",
        "https://www.legislation.gov.uk/asp/2017/2/section/17",
        "https://www.legislation.gov.uk/asp/2017/2/section/19",
        "https://revenue.scot/taxes/air-departure-tax/air-departure-tax-rates-bands",
        "https://www.legislation.gov.uk/ukpga/2016/11/section/17",
    )

    def formula_2027(firm, period, parameters):
        rate = parameters(period).gov.revenue_scotland.air_departure_tax.rate
        tax = 0
        for band in BANDS:
            for rate_name in RATES:
                passengers = firm(f"firm_adt_passengers_{band}_{rate_name}", period)
                tax = tax + max_(passengers, 0) * rate[band][rate_name]
        return tax

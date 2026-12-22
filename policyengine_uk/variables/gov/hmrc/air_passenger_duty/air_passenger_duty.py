from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = ("domestic", "band_a", "band_b", "band_c")
CLASSES = ("reduced", "standard", "higher")


class air_passenger_duty(Variable):
    value_type = float
    entity = Firm
    label = "Air passenger duty"
    documentation = (
        "UK air passenger duty on the chargeable passengers the firm carries "
        "as aircraft operator, which the operator pays (Finance Act 1994 "
        "s.28(2)(b)): each firm_apd_passengers_<band>_<class> input times "
        "its rate per passenger (s.30). Bands follow where the journey ends: "
        "domestic, band A (up to 2,000 miles from London), band B (2,001 to "
        "5,500 miles) and band C (further). Classes: the reduced rate for "
        "the lowest class, the standard rate for any other class, and the "
        "higher rate for aircraft of 20 tonnes or more seating no more than "
        "18 passengers. Rates change on 1 April and are read at 30 April, so "
        "the rates from 1 April apply to the whole year. They are modelled "
        "from 2015-16. Until 2022-23 there were two bands, so domestic "
        "journeys pay the band A rate and band C journeys the band B rate; "
        "years before 2015-16 give 0. Before 2023-24 the higher rates are "
        "stored as sums equal to the statutory multiples (6 or, for band B "
        "from 2019-20, 6.6 times the reduced rate); a reform to a pre-2023 "
        "reduced rate does not move them. The 2027-28 rates are law "
        "(Finance Act 2026 s.99); the 2028-29 rates are announced, not yet "
        "law. Negative inputs count as 0. Not modelled: Northern Ireland "
        "direct long-haul passengers, whose rate, set by the Northern "
        "Ireland Assembly under s.30A, is £0 (leave them out); the child, "
        "transit, connected-flight, pleasure-flight of 60 minutes or less "
        "(s.31(4A)) and Highlands and Islands (s.31(4B)) exemptions (inputs "
        "are chargeable passengers; the child exemption is valued, as a memo "
        "line only, in air_passenger_duty_child_exemption); and the extension of the higher rate to "
        "business jets from 1 April 2027 (Finance Bill 2026-27, not yet law). "
        "Departures from airports in Scotland pay air passenger duty up to "
        "2026-27. From 2027-28 they pay Scottish air departure tax "
        "(scottish_air_departure_tax), which the Scottish Government and "
        "Revenue Scotland have announced replaces air passenger duty there "
        "from 1 April 2027, so leave them out of the inputs. A passenger "
        "departing an airport in Scotland goes in the air departure tax inputs "
        "from the day air passenger duty stops applying there, and in the air "
        "passenger duty inputs until then, never both. The Scotland Act 2016 "
        "s.17(4) change to s.28(4) has effect only from a day the Treasury "
        "appoint by regulations (s.17(7)); none were found on 22 December "
        "2026. The model takes 1 April 2027, as announced; if the day is "
        "later, keep those passengers in until it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/9/section/28",
        "https://www.legislation.gov.uk/ukpga/1994/9/section/30",
        "https://www.gov.uk/guidance/rates-and-allowances-for-air-passenger-duty",
        "https://www.legislation.gov.uk/ukpga/2016/11/section/17",
        "https://www.gov.scot/policies/taxes/air-departure-tax/",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.air_passenger_duty.rate
        duty = 0
        for band in BANDS:
            for travel_class in CLASSES:
                passengers = firm(f"firm_apd_passengers_{band}_{travel_class}", period)
                duty = duty + max_(passengers, 0) * rate[band][travel_class]
        return duty

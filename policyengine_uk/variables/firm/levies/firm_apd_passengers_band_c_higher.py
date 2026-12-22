from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_apd_passengers_band_c_higher(Variable):
    value_type = float
    entity = Firm
    label = "Air passenger duty chargeable passengers, band C, higher rate"
    documentation = (
        "Chargeable passengers the firm carried as aircraft operator in the "
        "year on a journey ending anywhere else (over 5,500 miles from "
        "London; s.30(4A); before 1 April 2023 such a journey paid the band "
        "B rate), on an aircraft with an authorised take-off weight of 20 "
        "tonnes or more that is authorised to seat no more than 18 "
        "passengers (s.30(4E)-(4H)), whatever the class. The extension of "
        "the higher rate to business jets of 5.7 tonnes or more from 1 "
        "April 2027, proposed in Finance Bill 2026-27, is not yet law: such "
        "passengers stay in the reduced and standard rate inputs. "
        "Chargeable passengers only (Finance Act 1994 ss.28, 31): leave out "
        "exempt passengers (children under 2 without a seat (s.31(4)); "
        "children under 16 whose ticketed agreement provides for standard "
        "class travel, the only or lowest class, on every flight "
        "(s.31(4ZA)); transit, connected flights, pleasure flights of 60 "
        "minutes or less (s.31(4A)), Highlands and Islands departures "
        "(s.31(4B))). Also leave out Northern Ireland direct long-haul "
        "passengers, whose rate, set by the Northern Ireland Assembly under "
        "s.30A, is £0. From 2027-28 also leave out passengers departing "
        "airports in Scotland: they go in the firm_adt_passengers_* inputs of "
        "Scottish air departure tax, which is announced to replace air "
        "passenger duty there from 1 April 2027. Air passenger duty stops "
        "applying there only from a day the Treasury appoint by regulations "
        "(Scotland Act 2016 s.17(7)); if that day is later, keep those "
        "passengers in these inputs until it, and out of the air departure tax "
        "inputs. "
        "Crew and staff carried at the operator's expense for their duties on "
        "the flight, and passengers on military and other excluded flights, "
        "are not chargeable either (HMRC, Exemptions from air passenger duty). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/9/section/30",
        "https://www.legislation.gov.uk/ukpga/1994/9/section/31",
        "https://www.gov.uk/guidance/exemptions-from-air-passenger-duty",
    )

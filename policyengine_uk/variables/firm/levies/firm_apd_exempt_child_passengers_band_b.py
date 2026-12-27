from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_apd_exempt_child_passengers_band_b(Variable):
    value_type = float
    entity = Firm
    label = "Air passenger duty exempt child passengers, band B"
    documentation = (
        "Children the firm carried as aircraft operator in the year on a "
        "journey ending in a territory in Part 1A of Schedule 5A (2,001 to "
        "5,500 miles from London) who were not chargeable "
        "passengers only because of the child exemption in Finance Act 1994 "
        "s.31(4ZA): under 16 on the date of travel (under 12 for carriage "
        "beginning before 1 March 2016; the exemption starts with carriage "
        "beginning on 1 May 2015, Finance Act 2015 s.57(2)), with a ticket for "
        "standard class travel on every flight of the journey (s.30(10)-(12)). "
        "Leave out children under 2 without a seat of their own (s.31(4)), "
        "and children exempt for another reason (transit, connected flights, "
        "Highlands and Islands departures). The same Scottish rule applies as "
        "for the chargeable passenger inputs: from 2027-28 leave out children "
        "departing airports in Scotland, unless air passenger duty still "
        "applies there. Used only by the memo line "
        "air_passenger_duty_child_exemption; it never reduces air passenger "
        "duty, because the chargeable passenger inputs already leave these "
        "children out. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/9/section/31",
        "https://www.legislation.gov.uk/ukpga/2015/11/section/57",
        "https://www.gov.uk/guidance/exemptions-from-air-passenger-duty",
    )

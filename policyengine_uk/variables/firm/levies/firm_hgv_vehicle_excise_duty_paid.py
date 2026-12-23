from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hgv_vehicle_excise_duty_paid(Variable):
    value_type = float
    entity = Firm
    label = "Vehicle excise duty the firm paid on heavy goods vehicles"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the vehicle "
        "excise duty the firm paid in the year on goods vehicles over 3,500 "
        "kg registered in its name (Vehicle Excise and Registration Act 1994 "
        "s.1(1C) and Sch 1 Part VIII), as paid. Licences taken out from 1 "
        "July 2026 to 30 June 2027 at the £1 rate (Taxation (Energy and "
        "Vehicles) Act 2026 s.3) count at the £1 paid. No rate is coded: the "
        "tariff has about 47 rate codes by weight, axles and emissions "
        "class, and in 2026-27 and 2027-28 the duty turns on when each "
        "licence was taken out, so the tariff is to be built after 30 June "
        "2027. Leave out the HGV road user levy, which "
        "firm_hgv_road_user_levy computes, and vans, which "
        "firm_vehicle_excise_duty charges. Negative values are treated as 0. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/section/1",
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/part/VIII",
        "https://www.legislation.gov.uk/ukpga/2026/26/section/3/enacted",
    )

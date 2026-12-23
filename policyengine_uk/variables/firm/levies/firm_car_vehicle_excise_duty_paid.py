from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_car_vehicle_excise_duty_paid(Variable):
    value_type = float
    entity = Firm
    label = "Vehicle excise duty the firm paid on cars"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the vehicle "
        "excise duty the firm paid in the year on cars registered in its "
        "name (Vehicle Excise and Registration Act 1994 s.1(1C) and Sch 1), "
        "first-year rates and the higher rates for expensive cars included. "
        "A car registered to the firm goes here, never in household car "
        "data: the household car inputs (car_first_registration_date and "
        "the others household car_vehicle_excise_duty reads) are for cars "
        "registered to the person. A car the firm leases is registered to "
        "the lessor, so it belongs to the lessor's row and the firm "
        "supplies 0 for it. No rate is coded: the car rates are the "
        "household parameters under gov.dft.vehicle_excise_duty, which hold "
        "no 2027-28 values, and a firm-only copy of them would split one "
        "rule in two. Leave out vans, which firm_vehicle_excise_duty "
        "charges. Negative values are treated as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/section/1",
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1",
    )

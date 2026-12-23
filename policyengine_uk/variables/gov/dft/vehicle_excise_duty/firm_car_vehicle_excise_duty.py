from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_car_vehicle_excise_duty(Variable):
    value_type = float
    entity = Firm
    label = "Vehicle excise duty on the firm's cars"
    documentation = (
        "Vehicle excise duty on cars registered in the firm's name: the "
        "amount the firm supplies in firm_car_vehicle_excise_duty_paid, "
        "floored at 0. An amount supplied by the firm, not a computed rule, "
        "until the household car rates under gov.dft.vehicle_excise_duty "
        "hold 2027-28 values. A car registered to the firm is counted here, "
        "never in household car data; a leased car belongs to the lessor. "
        "No reform moves it: no rate is behind it. The duty has been "
        "charged in every model year, so a supplied amount counts in any "
        "year. In firm_tax only, not firm_only_tax: the car rates are "
        "household parameters, read by household vehicle_excise_duty, a "
        "term of gov_tax, so a rule built on them will be firm_tax only, "
        "like alcohol, tobacco and gambling duties, and a supplied amount "
        "never differs between baseline and reform."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/section/1",
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_car_vehicle_excise_duty_paid", period), 0)

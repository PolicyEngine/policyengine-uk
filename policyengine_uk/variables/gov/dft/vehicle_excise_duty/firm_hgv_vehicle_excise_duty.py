from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hgv_vehicle_excise_duty(Variable):
    value_type = float
    entity = Firm
    label = "Vehicle excise duty on the firm's heavy goods vehicles"
    documentation = (
        "Vehicle excise duty on goods vehicles over 3,500 kg registered in "
        "the firm's name: the amount the firm supplies in "
        "firm_hgv_vehicle_excise_duty_paid, floored at 0. An amount "
        "supplied by the firm, not a computed rule, until the tariff "
        "(Vehicle Excise and Registration Act 1994 Sch 1 Part VIII) is "
        "built after 30 June 2027. As paid, so licences taken out from 1 "
        "July 2026 to 30 June 2027 count at the £1 rate (Taxation (Energy "
        "and Vehicles) Act 2026 s.3). No reform moves it: no rate is behind "
        "it, and the £1 window cannot be switched off. The duty has been "
        "charged in every model year, so a supplied amount counts in any "
        "year. In firm_tax and firm_only_tax; household vehicle_excise_duty "
        "is cars only, so nothing is counted twice. The HGV road user levy "
        "is firm_hgv_road_user_levy."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/section/1",
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/part/VIII",
        "https://www.legislation.gov.uk/ukpga/2026/26/section/3/enacted",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_hgv_vehicle_excise_duty_paid", period), 0)

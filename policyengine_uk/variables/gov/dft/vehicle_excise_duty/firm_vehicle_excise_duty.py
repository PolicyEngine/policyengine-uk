from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_vehicle_excise_duty(Variable):
    value_type = float
    entity = Firm
    label = "Vehicle excise duty on the firm's vans"
    documentation = (
        "Vehicle excise duty on the vans registered in the firm's name: "
        "firm_light_goods_vehicles times the annual rate for a light goods "
        "vehicle (Vehicle Excise and Registration Act 1994 Sch 1 para 1J(a)), "
        "plus firm_light_goods_vehicles_reduced_rate times the reduced rate "
        "for lower-emission and pre-2011 electric vans (para 1J(b)), £140 from "
        "1 April 2013. "
        "Vans only. The licence is taken out by the registered person or, if "
        "someone else keeps the vehicle, by either of them (s.1(1C)); the model "
        "charges the registered person, so a leased van registered to the "
        "lessor is charged on the lessor, not on the firm that uses it. A new "
        "rate applies to licences taken out from 1 April. The model charges one "
        "12-month licence (s.3(1)) a van at the rate in force on 30 April; a "
        "fraction for a van kept part of the year approximates the duty net of "
        "the refund for unused months. The 2027-28 rate is announced, not yet "
        "law. Years before 2023-24 are not modelled and give 0. Not modelled: "
        "vans first registered before March 2001, which pay by engine size; "
        "the higher cost of six-month licences and the 5% addition for "
        "paying by instalments (s.4); business cars, including first-year rates "
        "and the expensive car supplement; heavy goods vehicles, including the "
        "£1 rate on goods vehicle licences taken out from 1 July 2026 to 30 "
        "June 2027 (Taxation (Energy and Vehicles) Act 2026 s.3), with no "
        "refund for licences taken out before 1 July 2026; and the electric "
        "vehicle duty announced from April 2028, which covers cars, not vans. "
        "The heavy goods vehicle road user levy is firm_hgv_road_user_levy; "
        "it is still charged in full on a lorry licensed at the £1 rate."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/22/section/1",
        "https://www.legislation.gov.uk/ukpga/1994/22/section/3",
        "https://www.legislation.gov.uk/ukpga/1994/22/section/4",
        "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/part/IB",
    )

    def formula_2023(firm, period, parameters):
        p = parameters(period).gov.dft.vehicle_excise_duty
        standard = max_(firm("firm_light_goods_vehicles", period), 0)
        reduced = max_(firm("firm_light_goods_vehicles_reduced_rate", period), 0)
        return (
            standard * p.light_goods_vehicle_rate
            + reduced * p.light_goods_vehicle_reduced_rate
        )

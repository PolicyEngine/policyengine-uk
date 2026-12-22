from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

CLASSES = {
    "class_2": "Class 2 (car, van up to 3.5 tonnes, or minibus up to 8 seats)",
    "class_3": "Class 3 (goods vehicle 3.5 to 12 tonnes, or bus up to 5 tonnes)",
    "class_4": "Class 4 (goods vehicle over 12 tonnes, or bus over 5 tonnes)",
}


class firm_mersey_gateway_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Mersey Gateway and Silver Jubilee Bridge tolls"
    documentation = (
        "Tolls a firm pays to cross the Mersey Gateway and Silver Jubilee "
        "bridges between Runcorn and Widnes (Halton Borough Council, collected "
        "by Merseyflow; England): the unregistered toll per crossing for each "
        "vehicle class times the firm's crossings in that class. From 1 April "
        "2025 the tolls are £2.40 (Class 2), £7.20 (Class 3) and £9.60 (Class "
        "4); Class 1 (motorcycles and local buses) crosses free. Not modelled: "
        "the lower tolls for registered sticker or video accounts, monthly "
        "passes, the local user discount scheme and penalty charge notices; "
        "supply the counts that pay the full charge. Each model year reads the "
        "toll in force on 30 April. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.merseyflow.co.uk/toll-charges",)

    def formula(firm, period, parameters):
        p = parameters(period).gov.local_authorities.road_charges.mersey_gateway
        total = 0
        for key in CLASSES:
            crossings = max_(firm(f"firm_mersey_gateway_{key}_crossings", period), 0)
            total = total + crossings * p[key]
        return total


class firm_mersey_gateway_class_2_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Mersey Gateway tolled crossings, Class 2"
    documentation = (
        "Crossings of the Mersey Gateway or Silver Jubilee Bridge by firm "
        f"vehicles in {CLASSES['class_2']} that pay the unregistered toll. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_mersey_gateway_class_3_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Mersey Gateway tolled crossings, Class 3"
    documentation = (
        "Crossings of the Mersey Gateway or Silver Jubilee Bridge by firm "
        f"vehicles in {CLASSES['class_3']} that pay the unregistered toll. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0


class firm_mersey_gateway_class_4_crossings(Variable):
    value_type = float
    entity = Firm
    label = "Mersey Gateway tolled crossings, Class 4"
    documentation = (
        "Crossings of the Mersey Gateway or Silver Jubilee Bridge by firm "
        f"vehicles in {CLASSES['class_4']} that pay the unregistered toll. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0

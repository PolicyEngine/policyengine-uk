from policyengine_uk.model_api import *


class has_mains_gas(Variable):
    label = "Has mains gas"
    documentation = (
        "Whether the home is connected to mains gas. Supply this input to "
        "override the default, which is true where gas_consumption is above "
        "zero. That input is spending on mains gas. Bottled gas (LPG) belongs "
        "in liquid_fuel_consumption, and lpg_kg and natural_gas_kg are road "
        "fuel, so none of them counts here. A connected home with no gas "
        "spending supplied reads as false unless overridden; "
        "gas_consumption_kwh is not read. Microcosm releases built from "
        "https://github.com/PolicyEngine/microcosm/pull/1260 on keep bottled "
        "gas out of gas_consumption. The older enhanced FRS files do not: they "
        "put oil, bottled gas and solid fuel in it, so there the default is "
        "true for many homes without mains gas and should not be used."
    )
    entity = Household
    definition_period = YEAR
    value_type = bool

    def formula(household, period, parameters):
        return household("gas_consumption", period) > 0

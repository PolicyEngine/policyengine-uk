from policyengine_uk.model_api import *


class firm_bus_heat_pump_off_gas_oil_lpg_installations(Variable):
    value_type = int
    entity = Firm
    label = "Off-gas-grid heat pumps replacing oil or LPG with a Boiler Upgrade Scheme grant"
    documentation = (
        "Of the air-to-water and ground source heat pumps counted in "
        "firm_bus_air_to_water_heat_pump_installations and "
        "firm_bus_ground_source_heat_pump_installations, the number installed "
        "in premises off the gas grid replacing an oil or LPG heating system, "
        "which attract an uplift on top of the heat pump grant. Read by "
        "firm_boiler_upgrade_scheme_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/boiler-upgrade-scheme-regulations-approved-standards-grant-categories-and-grant-levels/notice-of-approved-grant-categories-and-values-for-the-boiler-upgrade-scheme"

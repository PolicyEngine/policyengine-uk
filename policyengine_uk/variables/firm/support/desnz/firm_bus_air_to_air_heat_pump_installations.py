from policyengine_uk.model_api import *


class firm_bus_air_to_air_heat_pump_installations(Variable):
    value_type = int
    entity = Firm
    label = "Air-to-air heat pumps installed with a Boiler Upgrade Scheme grant"
    documentation = (
        "Number of air-to-air heat pumps installed in the year on the firm's "
        "premises in England or Wales with a Boiler Upgrade Scheme grant. "
        "Read by firm_boiler_upgrade_scheme_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/boiler-upgrade-scheme-regulations-approved-standards-grant-categories-and-grant-levels/notice-of-approved-grant-categories-and-values-for-the-boiler-upgrade-scheme"

from policyengine_uk.model_api import *


class firm_bus_biomass_boiler_installations(Variable):
    value_type = int
    entity = Firm
    label = "Biomass boilers installed with a Boiler Upgrade Scheme grant"
    documentation = (
        "Number of biomass boilers installed in the year with a Boiler "
        "Upgrade Scheme grant, in premises in England or Wales off the gas "
        "grid. Read by firm_boiler_upgrade_scheme_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/boiler-upgrade-scheme-regulations-approved-standards-grant-categories-and-grant-levels/notice-of-approved-grant-categories-and-values-for-the-boiler-upgrade-scheme"

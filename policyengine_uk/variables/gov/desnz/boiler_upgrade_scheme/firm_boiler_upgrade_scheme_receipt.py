from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.geography import Region

# Installation-count input for each parameter under
# gov.desnz.boiler_upgrade_scheme.grant. The off-gas oil or LPG count is a
# subset of the two heat pump counts and gets the uplift on top.
GRANT_INPUTS = {
    "air_to_water_heat_pump": "firm_bus_air_to_water_heat_pump_installations",
    "ground_source_heat_pump": "firm_bus_ground_source_heat_pump_installations",
    "air_to_air_heat_pump": "firm_bus_air_to_air_heat_pump_installations",
    "biomass_boiler": "firm_bus_biomass_boiler_installations",
    "off_gas_oil_or_lpg_uplift": "firm_bus_heat_pump_off_gas_oil_lpg_installations",
}


class firm_boiler_upgrade_scheme_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Boiler Upgrade Scheme grants received by the firm"
    documentation = (
        "Boiler Upgrade Scheme grants for low-carbon heating in England and "
        "Wales, paid from Exchequer funds by Ofgem for DESNZ. The MCS "
        "installer claims the grant and deducts it from the price, so the "
        "firm receives it as a lower price. Formula, for firms in England "
        "or Wales (firm_region): the sum over grant categories of the "
        "number of installations (the firm_bus_*_installations inputs, "
        "floored at 0) times the grant per installation under "
        "gov.desnz.boiler_upgrade_scheme.grant, plus the off-gas uplift for "
        "heat pumps replacing oil or LPG. The grant values are those in "
        "force from 21 July 2026, carried forward to later years, not a "
        "forecast. Values are read at 30 April, so model year 2027 (2027-28) "
        "is the first to read them; 2026-27 and earlier give 0 because the "
        "values in force before 21 July 2026 were not confirmed on an "
        "official page: not modelled, not a finding that nothing was paid. "
        "The £1,500 uplift (£9,000 in all) runs from 21 July 2026 to 31 "
        "March 2027 and so is not read in any model year. Not modelled: "
        "capacity limits, eligibility of the premises, and any reduction in "
        "capital allowances for grant-funded spending. The grant is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/boiler-upgrade-scheme-regulations-approved-standards-grant-categories-and-grant-levels/notice-of-approved-grant-categories-and-values-for-the-boiler-upgrade-scheme",
        "https://www.legislation.gov.uk/uksi/2022/565",
    )

    def formula(firm, period, parameters):
        grant = parameters(period).gov.desnz.boiler_upgrade_scheme.grant
        total = firm.filled_array(0.0)
        for category, input_name in GRANT_INPUTS.items():
            count = max_(firm(input_name, period), 0)
            total = total + count * getattr(grant, category)
        region = firm("firm_region", period)
        in_scheme_area = (region != Region.SCOTLAND) & (
            region != Region.NORTHERN_IRELAND
        )
        return where(in_scheme_area, total, 0)

from policyengine_uk.model_api import *


class nts_surface_rail_reference_year(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    label = "NTS regional surface-rail reference year"
    documentation = (
        "2025 when the published regional surface-rail reference is available, "
        "including later calculation years; zero when no estimate is available."
    )
    reference = "https://assets.publishing.service.gov.uk/media/6a9eca63474b8101ece4642f/nts0318.ods"

    def formula_2025_01_01(person, period, parameters):
        available = person("nts_surface_rail_reference_available", period)
        reference_year = parameters(period).gov.dft.nts.surface_rail_reference_year
        return where(available, reference_year, 0)

from policyengine_uk.model_api import *


class nts_surface_rail_reference_available(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    label = "NTS regional surface-rail reference availability"
    documentation = (
        "Whether the fixed 2025 NTS surface-rail reference covers the household's "
        "country and region. Only England with one of the nine English regions is "
        "covered, from 2025 onward. False before 2025 or outside that coverage."
    )
    reference = "https://assets.publishing.service.gov.uk/media/6a9eca63474b8101ece4642f/nts0318.ods"

    def formula_2025_01_01(person, period, parameters):
        country = person.household("country", period)
        region = person.household("region", period)
        regions = region.possible_values
        english_region = (
            (region == regions.NORTH_EAST)
            | (region == regions.NORTH_WEST)
            | (region == regions.YORKSHIRE)
            | (region == regions.EAST_MIDLANDS)
            | (region == regions.WEST_MIDLANDS)
            | (region == regions.EAST_OF_ENGLAND)
            | (region == regions.LONDON)
            | (region == regions.SOUTH_EAST)
            | (region == regions.SOUTH_WEST)
        )
        return (country == country.possible_values.ENGLAND) & english_region

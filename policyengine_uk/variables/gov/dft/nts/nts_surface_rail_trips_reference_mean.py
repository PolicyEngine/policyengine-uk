from policyengine_uk.model_api import *


class nts_surface_rail_trips_reference_mean(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    label = "NTS regional surface-rail trips reference mean"
    documentation = (
        "Fixed 2025 NTS annual surface-rail trips per resident in the household's "
        "English region. A published regional benchmark, not this person's travel. "
        "Zero denotes unavailable coverage when the availability flag is false. "
        "As an annual reference rate, monthly retrieval retains the annual mean."
    )
    reference = "https://assets.publishing.service.gov.uk/media/6a9eca63474b8101ece4642f/nts0318.ods"

    def formula_2025_01_01(person, period, parameters):
        available = person("nts_surface_rail_reference_available", period)
        region = person.household("region", period)
        regions = region.possible_values
        reference = parameters(period).gov.dft.nts.surface_rail_reference_mean
        return where(
            available,
            select(
                [
                    (region == regions.NORTH_EAST),
                    (region == regions.NORTH_WEST),
                    (region == regions.YORKSHIRE),
                    (region == regions.EAST_MIDLANDS),
                    (region == regions.WEST_MIDLANDS),
                    (region == regions.EAST_OF_ENGLAND),
                    (region == regions.LONDON),
                    (region == regions.SOUTH_EAST),
                    (region == regions.SOUTH_WEST),
                ],
                [
                    reference.NORTH_EAST,
                    reference.NORTH_WEST,
                    reference.YORKSHIRE,
                    reference.EAST_MIDLANDS,
                    reference.WEST_MIDLANDS,
                    reference.EAST_OF_ENGLAND,
                    reference.LONDON,
                    reference.SOUTH_EAST,
                    reference.SOUTH_WEST,
                ],
                default=0,
            ),
            0,
        )

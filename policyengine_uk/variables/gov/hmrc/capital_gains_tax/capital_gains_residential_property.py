from policyengine_uk.model_api import *


class capital_gains_residential_property(Variable):
    label = "Capital gains on residential property"
    documentation = (
        "Chargeable gains attributable to residential property before any "
        "realisation response. Include these gains in the total capital gains "
        "input. The model needs a positive total to tax any of these gains. "
        "It uses the residential property rates for this "
        "component. From 2025–26 the standard residential property and main "
        "rates are equal."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1A/2026-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/schedule/1B/2023-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1H/2019-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1H/2025-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1I/2026-04-06",
    )
    uprating = "gov.economic_assumptions.indices.capital_gains"

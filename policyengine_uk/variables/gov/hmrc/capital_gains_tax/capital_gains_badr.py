from policyengine_uk.model_api import *


class capital_gains_badr(Variable):
    label = "Capital gains for Business Asset Disposal Relief or Investors’ Relief"
    documentation = (
        "Gains eligible for Business Asset Disposal Relief or Investors’ Relief "
        "before any realisation response. Include these gains in the total "
        "capital gains input. The model needs a positive total to tax any of "
        "these gains. It uses the full Business Asset Disposal "
        "Relief lifetime limit as one annual cap for both reliefs and charges "
        "gains above it at the main rates."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/12/section/169N/2026-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/169VC/2026-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/169VK/2026-04-06",
    )
    uprating = "gov.economic_assumptions.indices.capital_gains"

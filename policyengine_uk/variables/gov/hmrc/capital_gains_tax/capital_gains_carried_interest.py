from policyengine_uk.model_api import *


class capital_gains_carried_interest(Variable):
    label = "Capital gains from carried interest"
    documentation = (
        "Carried interest gains before any realisation response. Include these "
        "gains in the total capital gains input. The model needs a positive "
        "total to tax any of these gains. It applies the carried "
        "interest capital gains tax rates. Under the standard parameters it uses "
        "the flat 32% rate for 2025–26 and continues to use it from 2026–27. "
        "Finance Act 2026 moves carried interest into the income tax framework "
        "from 2026–27."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1H/2019-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1H/2025-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/103KA/2025-04-06",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/58/enacted",
    )
    uprating = "gov.economic_assumptions.indices.capital_gains"

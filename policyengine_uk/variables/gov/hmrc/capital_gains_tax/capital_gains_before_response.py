from policyengine_uk.model_api import *
from policyengine_core.simulations import *


class capital_gains_before_response(Variable):
    label = "Capital gains before the realisation response"
    documentation = (
        "The person’s total net gains or losses for the tax year before the "
        "annual exempt amount and any modelled realisation response. The total "
        "includes any separately supplied relief, residential property and "
        "carried interest gains."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1/2026-04-06",
        "https://www.legislation.gov.uk/ukpga/1992/12/section/1K/2026-04-06",
    )
    uprating = "gov.economic_assumptions.indices.capital_gains"

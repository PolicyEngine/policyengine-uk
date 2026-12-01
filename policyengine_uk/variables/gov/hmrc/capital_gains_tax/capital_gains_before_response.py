from policyengine_uk.model_api import *
from policyengine_core.simulations import *


class capital_gains_before_response(Variable):
    label = "Capital gains before the realisation response"
    documentation = (
        "Supply the person’s total net gains or losses before the annual exempt "
        "amount and any modelled realisation response. Include any separately "
        "supplied relief, residential property and carried-interest gains in "
        "that total."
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

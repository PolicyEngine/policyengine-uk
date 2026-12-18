from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_applies_partial_exemption_de_minimis(Variable):
    label = "Partial exemption de minimis tests applied"
    documentation = (
        "Whether the partial exemption de minimis tests are applied to the "
        "firm (SI 1995/2518 regs 105A and 106). Where they are met, the "
        "firm's exempt input tax is treated as attributable to taxable "
        "supplies, so all its input VAT is recoverable. The tests are "
        "mandatory in law, so this defaults to true. Set it to false for a "
        "firm whose recovery should follow the taxable share alone, such as "
        "one whose input tax is already adjusted for the tests or one with "
        "a longer period not subject to them (reg 107(1)(e))."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = True
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/106"

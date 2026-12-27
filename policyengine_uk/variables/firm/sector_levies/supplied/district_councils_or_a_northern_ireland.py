from policyengine_uk.model_api import *


class firm_ni_section_76_payments_paid(Variable):
    value_type = float
    entity = Firm
    label = "Section 76 planning agreement payments (Northern Ireland)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: sums the firm "
        "pays a council or Northern Ireland department under section 76 "
        "planning agreements, negotiated for each site. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nia/2011/25/section/76"

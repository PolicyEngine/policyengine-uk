from policyengine_uk.model_api import *


class firm_broadcasting_additional_payments_paid(Variable):
    value_type = float
    entity = Firm
    label = "Additional payments by Channel 3, Channel 5 and national radio licensees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "additional payments (cash bid and percentage of qualifying "
        "revenue) set in the firm's Channel 3, Channel 5 or national radio "
        "licence, which Ofcom pays into the Consolidated Fund. Amounts are "
        "set licence by licence and are near nil today. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/21/section/400"

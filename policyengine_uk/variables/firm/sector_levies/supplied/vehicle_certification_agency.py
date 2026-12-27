from policyengine_uk.model_api import *


class firm_vca_fixed_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "VCA fixed certification, compliance review and admin fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the fixed "
        "fees the firm paid the Vehicle Certification Agency for approval "
        "certificates (£1.10 to £250), compliance reviews (£28 to £350) and "
        "administration (£37 to £90), and its equipment-use fees, beside "
        "the hourly charges. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/992/made"

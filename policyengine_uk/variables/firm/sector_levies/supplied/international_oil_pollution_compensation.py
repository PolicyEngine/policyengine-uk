from policyengine_uk.model_api import *


class firm_iopc_contributions_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "IOPC contributions not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: IOPC Fund "
        "contributions other than the rows of "
        "gov.fees.international_oil_pollution_compensation: later Major "
        "Claims Fund calls, deferred invoices and any Supplementary Fund "
        "levy. A term of firm_statutory_levies through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://iopcfunds.org/wp-content/uploads/2025/12/Contributions-to-the-IOPC-Funds-2025_e.pdf"

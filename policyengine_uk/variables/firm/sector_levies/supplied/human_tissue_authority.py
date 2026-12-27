from policyengine_uk.model_api import *


class firm_hta_other_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "HTA fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Human Tissue "
        "Authority fees other than the main-site annual licence fee rows: "
        "satellite site fees, activity add-ons, organ donation and "
        "transplantation add-ons, application fees and the import-only and "
        "further-licence fees (HTA fees 2026/27). A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.hta.gov.uk/sites/default/files/2026-04/Fees%20for%202026-27.pdf"
    )

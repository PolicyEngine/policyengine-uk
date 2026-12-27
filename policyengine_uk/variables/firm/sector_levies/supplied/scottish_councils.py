from policyengine_uk.model_api import *


class firm_scottish_council_tax_premium_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish council tax premium on empty and second homes"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the council "
        "tax premium the firm paid on second homes and long-term empty "
        "dwellings it owns in Scotland, above the council tax it would "
        "otherwise pay (SSI 2013/45 regs 3A and 4A, as amended by SSI "
        "2026/169 from 1 April 2026). Each council sets the percentage, "
        "with no upper limit since 1 April 2026. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2026/169/made"


class firm_scottish_hmo_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish HMO licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the house in "
        "multiple occupation licence fees the firm paid Scottish councils "
        "under the Housing (Scotland) Act 2006 s161. Each council sets the "
        "fee; no national maximum was found. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/asp/2006/1/part/5"

from policyengine_uk.model_api import *


class firm_section_75_payments_paid(Variable):
    value_type = float
    entity = Firm
    label = "Section 75 planning obligation payments (Scotland)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: cash the firm "
        "pays a Scottish planning authority under a section 75 planning "
        "obligation (a lump sum or periodic payments), as negotiated for "
        "each site; works in kind are not a payment. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1997/8/section/75"


class firm_scottish_planning_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Planning application fees (Scotland) not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Scottish "
        "planning application fees other than the dwelling, non-residential "
        "floorspace, no-buildings and permission in principle rows of "
        "gov.fees.scottish_planning_authorities: the other categories of "
        "the Fees for Applications (Scotland) Regulations 2022 Schedule 1. "
        "A term of firm_statutory_fees through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2026/49/made"

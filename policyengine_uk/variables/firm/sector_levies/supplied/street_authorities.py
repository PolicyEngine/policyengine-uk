from policyengine_uk.model_api import *


class firm_section_50_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Section 50 street works licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the section "
        "50 street works licence fees the firm paid street authorities in "
        "England and Wales: the reasonable fee for granting the licence and "
        "the annual administration fee each authority sets (New Roads and "
        "Street Works Act 1991 s50 and Sch 3 para 2). Not inspection fees "
        "or s74 overrun charges. A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1991/22/schedule/3"

from policyengine_uk.model_api import *


class firm_section_278_highway_works_paid(Variable):
    value_type = float
    entity = Firm
    label = "Highway works agreement (section 278) payments"
    documentation = (
        "An amount supplied by the firm, not a computed rule: what the firm "
        "pays a highway authority in England or Wales under a section 278 "
        "agreement: the whole or part of the cost of the agreed highway "
        "works, plus the authority's fees under the agreement. There is no "
        "national rate; each agreement is negotiated. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1980/66/section/278"


class firm_skip_permission_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Skip permission fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees the firm "
        "pays a highway authority in England or Wales to consider "
        "applications for permission to put a skip on the highway (Highways "
        "Act 1980 s139), set by the authority having regard to its costs "
        "with no national maximum (SI 1998/948 regs 3 and 4, Schedule Table "
        "1 item 1). A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/find-licences/skip-operator-licence"


class firm_scaffolding_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scaffolding licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees the firm "
        "pays a highway authority in England or Wales to consider "
        "applications for a licence to put scaffolding on the highway "
        "(Highways Act 1980 s169), set by the authority having regard to "
        "its costs with no national maximum (SI 1998/948 regs 3 and 4, "
        "Schedule Table 1 item 2). A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1980/66/section/169"

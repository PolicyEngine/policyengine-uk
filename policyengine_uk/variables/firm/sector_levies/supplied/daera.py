from policyengine_uk.model_api import *


class firm_daera_marine_licence_other_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Other DAERA marine licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Northern "
        "Ireland marine licence fees other than the Table 1 construction "
        "licence row: dredging, dredge disposal, tracer dyes and biocides, "
        "marine minerals and renewables (SR 2011/77 Schedule Part 2 Tables "
        "2 to 8), the EIA screening and scoping fees, and Table 1 fees for "
        "applications in a second cost band. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/publications/marine-licensing-northern-ireland-application-fees-2026"


class firm_daera_marine_project_cost(Variable):
    value_type = float
    entity = Firm
    label = "Project cost of the firm's Northern Ireland marine construction licence applications"
    documentation = (
        "The project cost, in pounds, of the marine construction licence "
        "applications the firm makes in Northern Ireland in the year, which "
        "picks the band of the Table 1 fee (SR 2011/77 Schedule Part 2). An "
        "input, not a charge: it is the tier measure of the fee table row "
        "gov.fees.daera.marine_construction_licence. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/publications/marine-licensing-northern-ireland-application-fees-2026"

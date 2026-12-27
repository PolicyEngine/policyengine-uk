from policyengine_uk.model_api import *


class firm_hmo_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "HMO licence fees (England and Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: licence fees "
        "the firm pays a council in England or Wales for houses in multiple "
        "occupation under mandatory or additional licensing (Housing Act "
        "2004 Part 2, s63). Each council sets its fee; there is no national "
        "amount or cap. A licence lasts up to 5 years. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/house-in-multiple-occupation-licence"


class firm_selective_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Selective licensing fees (private rented homes, England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: licence fees "
        "the firm pays a council in England for privately rented homes in a "
        "selective licensing area (Housing Act 2004 Part 3, ss80 and 87). "
        "Each council sets its fee in its designation; there is no national "
        "amount or cap. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/selective-licensing-in-the-private-rented-sector-a-guide-for-local-authorities/selective-licensing-in-the-private-rented-sector-a-guide-for-local-authorities"

from policyengine_uk.model_api import *


class firm_wales_special_procedures_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Special procedures licence and premises approval fees (Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees for "
        "special procedure practitioner licences (tattooing, piercing, "
        "acupuncture, electrolysis; 3 years) and premises or vehicle "
        "approvals, set by each local authority in Wales having regard to "
        "its costs. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/wsi/2024/1244/made"

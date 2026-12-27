from policyengine_uk.model_api import *


class firm_special_police_services_paid(Variable):
    value_type = float
    entity = Firm
    label = "Special police services charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: charges for "
        "special police services the firm requests (for example policing at "
        "football matches and events), on the scale each local policing "
        "body sets (officer hours by rank plus overheads). A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1996/16/section/25"

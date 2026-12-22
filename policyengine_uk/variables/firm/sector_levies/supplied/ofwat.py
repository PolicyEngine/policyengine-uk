from policyengine_uk.model_api import *


class firm_ofwat_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Ofwat licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the licence "
        "fees the firm paid Ofwat as a water or sewerage appointee or "
        "licensee, determined each year under its licence conditions (Water "
        "Industry Act 1991 s11(c)). The methodology and amounts could not "
        "be read. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1991/56/section/11"

from policyengine_uk.model_api import *


class firm_btp_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "British Transport Police charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the charges "
        "the firm paid the British Transport Police Authority under its "
        "police services agreement (Railways and Transport Safety Act 2003 "
        "s33), its share of the Authority's budget under the Authority's "
        "cost allocation model. There is no published rate. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/20/section/33"

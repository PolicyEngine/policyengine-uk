from policyengine_uk.model_api import *


class firm_water_infrastructure_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Water and sewer infrastructure charges for new connections"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the water and "
        "sewerage infrastructure charges the firm paid undertakers in "
        "England and Wales for new connections, under each undertaker's "
        "yearly new connections charges scheme (Water Industry Act 1991 "
        "ss144ZA, 146(2)-(4)), plus site-specific charges. There is no "
        "national amount. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1991/56/section/144ZA"

from policyengine_uk.model_api import *


class firm_ni_land_registration_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "NI land registration fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Land and "
        "Property Services land registration fees other than the scale and "
        "first registration rows of gov.fees.land_and_property_services: "
        "charge registration fees in Part II of Schedule 1 (transfer of "
        "charge at least £100 on paper or £80 electronic per charge) and "
        "other fees. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2014/139/schedule/1"

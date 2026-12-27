from policyengine_uk.model_api import *


class firm_sewer_flooding_payments(Variable):
    value_type = float
    entity = Firm
    label = "Sewer flooding payments the firm made"
    documentation = (
        "An amount supplied, not a computed rule: payments the firm, as a "
        "sewerage company in England or Wales, made in the year to "
        "customers whose property was flooded from a sewer (SI 2008/594). "
        "Each payment depends on the customer's yearly sewerage charge, "
        "within a minimum and maximum. A term of "
        "firm_penalties_and_awards through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2008/594/regulation/11"

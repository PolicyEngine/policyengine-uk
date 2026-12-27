from policyengine_uk.model_api import *


class firm_tobacco_uid_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Tobacco unique identifier charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the charges "
        "the firm pays the UK ID issuer for unique identifiers on unit "
        "packets of cigarettes and hand-rolling tobacco (a contract price, "
        "which must be non-discriminatory and proportionate to the number "
        "of identifiers). A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/guidance/put-unique-identifiers-uids-on-your-tobacco-products"

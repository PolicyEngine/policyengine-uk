from policyengine_uk.model_api import *


class firm_natural_england_licence_charges_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Natural England wildlife licence charges not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Natural "
        "England wildlife licence charges other than the rows of "
        "gov.fees.natural_england: the fixed parts (£73 or £700) of some "
        "other individual licences under the Wildlife Licence Charges "
        "(England) Order 2025. A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2025/236/schedule/made"

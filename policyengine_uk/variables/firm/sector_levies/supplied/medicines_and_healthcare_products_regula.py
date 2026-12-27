from policyengine_uk.model_api import *


class firm_mhra_medicines_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "MHRA medicines fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: MHRA "
        "medicines fees other than the periodic, major national application "
        "and inspection-day rows of "
        "gov.fees.medicines_and_healthcare_products_regula: the other "
        "application, variation and service fees in SI 2016/190. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/mhra-fees/current-mhra-fees"


class firm_mhra_device_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "MHRA medical device fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: MHRA medical "
        "device approved body and clinical investigation fees other than "
        "the rows of gov.fees.medicines_and_healthcare_products_regula: "
        "medicinal substance consultation fees under reg 56C (£4,953 to "
        "£50,644 by type) and actual travel costs and expenses of "
        "inspections. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2025/749/made"

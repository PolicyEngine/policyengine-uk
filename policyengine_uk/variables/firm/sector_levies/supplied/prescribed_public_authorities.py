from policyengine_uk.model_api import *


class firm_twa_order_advice_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Transport and Works Act order advice fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees "
        "prescribed public authorities charge the firm, as applicant for a "
        "Transport and Works Act 1992 order, for advice and services on the "
        "application, under each authority's published statement and capped "
        "at the costs reasonably incurred (applications from 20 November "
        "2026). A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/1137/made"

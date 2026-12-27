from policyengine_uk.model_api import *


class firm_wales_council_tax_premium_paid(Variable):
    value_type = float
    entity = Firm
    label = "Council tax premium on empty and second homes (Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the council "
        "tax premium the firm pays on long-term empty homes and second "
        "homes it owns in Wales, at the premium each council sets of up to "
        "300% (Local Government Finance Act 1992 ss12A, 12B). A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/14/section/12A"

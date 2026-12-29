from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_surchargeable_unauthorised_payments_received(Variable):
    value_type = float
    entity = Firm
    label = "Firm surchargeable unauthorised employer payments received"
    documentation = (
        "The part of firm_unauthorised_payments_received that is "
        "surchargeable under Finance Act 2004 section 213: all unauthorised "
        "employer payments in a surcharge period, where the share of the "
        "scheme's sums and assets they use up, measured from a reference "
        "date, reaches 25% within 12 months. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2004/12/section/209",
        "https://www.legislation.gov.uk/ukpga/2004/12/section/213",
    )

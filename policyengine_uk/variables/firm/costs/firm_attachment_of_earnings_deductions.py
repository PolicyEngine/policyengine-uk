from policyengine_uk.model_api import *


class firm_attachment_of_earnings_deductions(Variable):
    value_type = float
    entity = Firm
    label = "Attachment of earnings deductions on which the firm kept the employer's £1"
    documentation = (
        "The number of deductions the firm made in the year under court "
        "attachment of earnings orders (England, Wales and Northern Ireland) "
        "or earnings arrestments (Scotland) on which it took the employer's "
        "administrative deduction. Taking it is optional, so count only "
        "those. Council tax, child maintenance and DWP deductions from "
        "earnings are not included: their own rules have not been read. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True

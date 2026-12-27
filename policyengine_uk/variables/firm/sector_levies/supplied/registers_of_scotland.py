from policyengine_uk.model_api import *


class firm_ros_other_registration_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Other Registers of Scotland fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Registers of "
        "Scotland fees not in the coded rows, chiefly voluntary "
        "registrations (SSI 2014/188 Schedule 1 Part 1 column 4) and other "
        "items in the Schedule. A term of firm_statutory_fees through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2014/188/schedule/1"

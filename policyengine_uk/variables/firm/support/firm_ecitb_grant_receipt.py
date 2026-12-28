from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ecitb_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "ECITB training grants received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: training grants the "
        "Engineering Construction Industry Training Board paid the firm in "
        "the year. The ECITB funds them from its training levy, so they are "
        "levy-funded support, recorded gross beside the levy the firm pays "
        "and never netted off it. The rates are published in a grant policy "
        "file that has not been read, so the firm supplies the total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ecitb.org.uk/engineering-training-grants/"

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bank_levy_allowance_share(Variable):
    value_type = float
    entity = Firm
    label = "Firm share of the bank levy allowance"
    documentation = (
        "Share of the £20 billion bank levy allowance given to this firm. "
        "The levy is charged on a whole banking group or a stand-alone bank "
        "(Finance Act 2011 Sch 19 paras 4 and 5), which has one allowance; "
        "where a group is split over several firm rows, this model "
        "convention spreads the allowance between them, so the shares "
        "should sum to at most one. The default of 1 gives a stand-alone "
        "bank, or a group in one row, the whole allowance. Shares in "
        "proportion to each row's chargeable total reproduce the group "
        "charge exactly. Values are clipped to between 0 and 1."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 1
    reference = "https://www.legislation.gov.uk/ukpga/2011/11/schedule/19/paragraph/6"

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pillar_two_excess_profit(Variable):
    value_type = float
    entity = Firm
    label = "Firm Pillar Two excess profit"
    documentation = (
        "The firm's share of the UK excess profit for the domestic top-up "
        "tax: the adjusted profits of the group's standard members in the "
        "UK less their losses, less the substance based income exclusion "
        "(Finance (No. 2) Act 2023 s.194(1) Steps 3 and 4, applied by "
        "s.272(1)). Supply it in sterling for the firm's accounting period. "
        "Where a group is split over several firm rows, the UK excess profit "
        "is shared between them by a model convention, and the rows should "
        "sum to the group's figure; the Act shares the top-up amount by an "
        "allocation key instead (s.272(3A)). The group total is right only "
        "if every row of a group carries the same UK rate and non-negative "
        "shares. Negative values are treated as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/194",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/195",
    )

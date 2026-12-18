from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_aia_transition_restricted_share(Variable):
    value_type = float
    entity = Firm
    label = (
        "Share of the firm's annual investment allowance spend under the lower limit"
    )
    documentation = (
        "In 2015-16 and 2018-19, the share of the year's plant and machinery "
        "spend that falls where the lower annual investment allowance limit "
        "applies: from 1 January 2016 in 2015-16 (at most 91/366 x £200,000 "
        "of allowance), and before 1 January 2019 in 2018-19 (at most "
        "£200,000). It applies alike to second-hand and new, main-rate and "
        "special-rate spend. Values outside 0 to 1 are clipped, and it has no "
        "effect in other years. The default of 0 is the timing that gives the "
        "most allowance, not an estimate. It is separate from "
        "firm_main_rate_first_year_allowance_share_from_1_january, which "
        "matters from 2025-26."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2014/26/schedule/2",
        "https://www.legislation.gov.uk/ukpga/2019/1/schedule/13",
    )

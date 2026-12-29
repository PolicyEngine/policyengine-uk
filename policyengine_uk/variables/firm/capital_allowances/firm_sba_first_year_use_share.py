from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sba_first_year_use_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the year that the firm's new structures were in use"
    documentation = (
        "For the structures and buildings in firm_capex_structures, the days "
        "in the year from the later of first qualifying use and the spend, "
        "over the days in the year (over the 154 days from 29 October 2018 in "
        "2018-19, when the allowance started). For several buildings, weight "
        "by cost. Values outside 0 to 1 are clipped. The default of 1 gives a "
        "full year's allowance, the most the firm could have."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/270EA",
        "https://www.gov.uk/hmrc-internal-manuals/capital-allowances-manual/ca91400",
    )

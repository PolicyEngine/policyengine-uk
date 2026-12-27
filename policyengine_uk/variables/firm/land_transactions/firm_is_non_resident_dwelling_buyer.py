from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_non_resident_dwelling_buyer(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is non-resident for the SDLT surcharge on dwellings"
    documentation = (
        "Whether the firm is non-resident under Finance Act 2003 Sch 9A when it "
        "buys dwellings: not UK resident for corporation tax, or a UK resident "
        "close company under non-UK control that is not an excluded company. A "
        "partnership is non-resident if any partner is; an individual partner "
        "is if present in the UK on fewer than 183 days in the 365 days ending "
        "on the purchase (paras 2 and 5). It then pays "
        "gov.hmrc.stamp_duty.residential.non_resident_surcharge.rate on top of "
        "each residential rate. Stamp Duty Land Tax only: it has no effect in "
        "Scotland, or in Wales from April 2018. It is separate from "
        "firm_small_profits_rate_excluded, which uses other tests. Defaults to "
        "false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/section/75ZA",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/9A",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/9A/paragraph/7",
    )

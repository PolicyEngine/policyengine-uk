from policyengine_uk.model_api import *


class meets_northern_ireland_benefit_cap_payment_continuing_claimant_condition(
    Variable
):
    value_type = bool
    entity = BenUnit
    label = "On benefits every day since Northern Ireland's benefit cap started"
    documentation = (
        "Whether the family meets the entry condition that Northern Ireland's "
        "benefit cap payment for Housing Benefit had until 9 February 2022. "
        "The person must have been entitled to a benefit that the cap counts "
        "every day from 30 May 2016 to the first time the cap cut their "
        "Housing Benefit. For the lower cap the days run from 6 November "
        "2016. It is false until a user or dataset sets it, and it matters "
        "only in years up to 2019-20."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/nisr/2016/178/regulation/4/2017-04-06"

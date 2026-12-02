from policyengine_uk.model_api import *


class has_transferred_to_cdp(Variable):
    label = "Has an award of Child Disability Payment during case transfer"
    documentation = (
        "Set for a reported Scottish award during the rollout years, including "
        "a new Scottish award or an award recorded in the legacy categories. "
        "After case transfer, the model routes legacy categories by age and residence."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ssi/2021/174/contents"

from policyengine_uk.model_api import *


class bsp_higher_rate_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Bereavement Support Payment higher rate condition"
    documentation = (
        "Whether the survivor was pregnant or entitled to Child Benefit at the death, "
        "or later became entitled for a child or qualifying young person who lived "
        "with either partner immediately before the death."
    )
    definition_period = ETERNITY
    reference = "https://www.legislation.gov.uk/uksi/2017/410/regulation/4"

from policyengine_uk.model_api import *


class adult_disability_payment(Variable):
    label = "Adult Disability Payment"
    documentation = (
        "Annualised reported Scottish disability award using independent "
        "rates. Use the ADP categories for native awards. Legacy PIP "
        "category and score inputs still work after transfer. Set "
        "has_transferred_to_adp for an award during the rollout years. "
        "A directly supplied PIP payment amount remains an explicit PIP "
        "override. From age 16 the model can derive both components from "
        "individual activity descriptors or points. It does not assess "
        "presence rules or award weeks."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = ["adp_daily_living", "adp_mobility"]

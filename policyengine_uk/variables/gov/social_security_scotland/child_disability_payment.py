from policyengine_uk.model_api import *


class child_disability_payment(Variable):
    label = "Child Disability Payment"
    documentation = (
        "Annualised reported Scottish disability award using independent "
        "rates. Use the CDP categories for native awards. After case "
        "transfer, the model reads legacy DLA categories for under-18s "
        "when native categories are unavailable. Use has_transferred_to_cdp "
        "for rollout awards or a qualifying award continuing past 18. "
        "Directly supplied DLA payment amounts remain explicit DLA overrides. "
        "The model does not assess care needs or prorate award weeks."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = ["cdp_care", "cdp_mobility"]

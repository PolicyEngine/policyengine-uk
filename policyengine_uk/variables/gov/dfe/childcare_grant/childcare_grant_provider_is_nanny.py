from policyengine_uk.model_api import *


class childcare_grant_provider_is_nanny(Variable):
    value_type = bool
    entity = Person
    label = "Childcare provider is a nanny for Childcare Grant"
    documentation = (
        "Whether the childcare provider is a nanny for Childcare Grant purposes. "
        "This can be set explicitly in simulations. Care by a nanny is excluded "
        "in academic years beginning on or after 1 August 2026."
    )
    definition_period = YEAR
    default_value = False
    set_input = set_input_dispatch_by_period

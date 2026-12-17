from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_northern_ireland_industrial_derating(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's Northern Ireland property is derated as industrial"
    documentation = (
        "Whether the firm's property in Northern Ireland is distinguished in "
        "the NAV list as occupied and used wholly for industrial purposes, "
        "so that it is rated on a share of its net annual value (Rates (NI) "
        "Order 1977 Sch 7 para 4). It applies to all the firm's properties, "
        "and only where they are occupied. It is separate from "
        "firm_is_industrial_property, the qualifying industrial test for "
        "empty property rules."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False

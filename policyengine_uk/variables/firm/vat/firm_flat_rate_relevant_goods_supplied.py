from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_flat_rate_relevant_goods_supplied(Variable):
    label = (
        "Spending on relevant goods is supplied for the VAT limited cost trader test"
    )
    documentation = (
        "Whether firm_flat_rate_relevant_goods_expenditure is supplied, so "
        "that the limited cost trader test is computed from it. Defaults to "
        "false, which takes firm_is_limited_cost_trader as given; without "
        "the flag every firm with no spending recorded would be a limited "
        "cost trader."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55A"

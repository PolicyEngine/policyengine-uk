from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_scotland_accommodation_charges(Variable):
    value_type = float
    entity = Firm
    label = "Accommodation charges liable to Scottish visitor levy"
    documentation = (
        "Accommodation portion (s5(2), (3): excluding meals, drinks, parking, "
        "laundry, entertainment and transport) of the firm's chargeable "
        "transactions for overnight accommodation in a Scottish council area "
        "with a visitor levy scheme other than Edinburgh and West "
        "Dunbartonshire (which have their own inputs), before VAT, counting "
        "only nights within the council's maximum number of nights (s7; "
        "Edinburgh: the first 5) and leaving out exempt stays. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/5",
        "https://www.legislation.gov.uk/asp/2024/8/section/7",
    )

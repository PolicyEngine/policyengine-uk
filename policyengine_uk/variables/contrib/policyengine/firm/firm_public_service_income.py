from policyengine_uk.model_api import *


class firm_public_service_income(Variable):
    label = "Income from services the firm sells to the state (memo)"
    documentation = (
        "A memo of what the state pays the firm for services it provides: "
        "concessionary travel and fare cap reimbursements, funded early years "
        "places, NHS pharmacy, dental, optical and nursing-care fees, and "
        "similar. These are sales, not support, so they are kept out of "
        "firm_support_received, and they are not added to any total. Some "
        "terms are computed from published national rates and some are "
        "amounts supplied for the firm; each term's documentation says which."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_air_discount_scheme_income",
        "firm_england_bus_fare_cap_income",
        "firm_england_concessionary_travel_income",
        "firm_scotland_bus_fare_cap_income",
        "firm_scotland_concessionary_travel_income",
    ]

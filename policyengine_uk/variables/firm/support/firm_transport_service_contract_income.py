from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_transport_service_contract_income(Variable):
    value_type = float
    entity = Firm
    label = "Income from public transport service contracts"
    documentation = (
        "An amount supplied, not a computed rule: what public bodies paid the "
        "firm in the year to run transport services under a contract or a "
        "public service obligation. It covers passenger rail contracts, the "
        "Clyde and Hebrides and Northern Isles ferry contracts, public "
        "service obligation air routes (including Derry to London), "
        "council-tendered bus services (including those Welsh councils secure "
        "with the Bus Network Grant), and the reimbursement of concessionary "
        "fares in Northern Ireland. Leave out "
        "firm_england_concessionary_travel_income, "
        "firm_scotland_concessionary_travel_income, "
        "firm_england_bus_fare_cap_income, firm_scotland_bus_fare_cap_income "
        "and firm_air_discount_scheme_income, which have their own variables, "
        "and grants, which are support. Each contract or funding agreement "
        "sets its own terms, so the firm enters what it was paid. It is a "
        "sale, already in the firm's turnover, not support: it is a term of "
        "the memo firm_public_service_income and of no other total. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.wales/39m-boost-bus-passengers-wales",
        "https://www.transport.gov.scot/publication/transport-scotland-section-70-return-2025-26/clyde-and-hebrides-ferry-services/",
        "https://dataportal.orr.gov.uk/statistics/finance/rail-industry-finance/",
    ]

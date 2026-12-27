from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_edinburgh_accommodation_charges(Variable):
    value_type = float
    entity = Firm
    label = "Accommodation charges liable to the Edinburgh visitor levy"
    documentation = (
        "Accommodation portion (Visitor Levy (Scotland) Act 2024 s5(2), (3): "
        "excluding meals, drinks, parking, laundry, entertainment and "
        "transport) of the firm's chargeable transactions for overnight "
        "accommodation in the City of Edinburgh, before VAT, counting only the "
        "first 5 nights of each stay and leaving out exempt stays. Defaults to "
        "0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/5",
        "https://www.edinburgh.gov.uk/business/visitor-levy-edinburgh",
    )

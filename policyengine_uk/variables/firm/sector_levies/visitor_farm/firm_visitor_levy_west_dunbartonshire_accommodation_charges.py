from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_visitor_levy_west_dunbartonshire_accommodation_charges(Variable):
    value_type = float
    entity = Firm
    label = "Accommodation charges liable to the West Dunbartonshire visitor levy"
    documentation = (
        "Accommodation portion (Visitor Levy (Scotland) Act 2024 s5(2), (3)) of "
        "the firm's chargeable transactions for overnight accommodation in West "
        "Dunbartonshire, whole stay, leaving out exempt stays and stays booked "
        "and paid before 1 October 2026. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/asp/2024/8/section/5",
        "https://www.west-dunbarton.gov.uk/business/visitor-levy/west-dunbartonshire-visitor-levy-scheme",
    )

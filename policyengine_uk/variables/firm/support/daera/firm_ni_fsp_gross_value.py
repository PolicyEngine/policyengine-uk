from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fsp_gross_value(Variable):
    value_type = float
    entity = Firm
    label = "Farm Sustainability Payment before capping"
    documentation = (
        "The firm's Farm Sustainability Payment for the scheme (calendar) "
        "year before capping: the entitlements it activates (at least 3, on "
        "at least 3 ha) times its own entitlement unit values. Unit values "
        "are specific to each business and not published as one rate, so "
        "the firm supplies the gross amount. Take off any reduction for a "
        "late claim or an over-declared area first; leave in the penalties "
        "for missed training, which the model takes off. Read by "
        "firm_ni_farm_sustainability_payment_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"

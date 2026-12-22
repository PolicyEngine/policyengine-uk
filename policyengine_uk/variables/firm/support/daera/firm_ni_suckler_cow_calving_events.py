from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_suckler_cow_calving_events(Variable):
    value_type = float
    entity = Firm
    label = "Calving events eligible for the Suckler Cow Scheme"
    documentation = (
        "Eligible calving events the firm claims for under Northern Ireland's "
        "Suckler Cow Scheme in the scheme year that starts on 1 April of the "
        "model year: a heifer's first calving at 21 months or older and no "
        "older than the year's maximum age (34 months in 2025-26, 32 in "
        "2026-27, 30 in 2027-28, 29 in 2028-29), or a cow's calving 271 days "
        "or more after its last and within the year's maximum interval (415, "
        "405, 395 and 385 days). The firm must claim the Farm Sustainability "
        "Payment and opt in. Read by firm_ni_suckler_cow_receipt. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "calving event"
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"

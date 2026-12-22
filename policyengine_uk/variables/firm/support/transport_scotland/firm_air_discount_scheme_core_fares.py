from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_air_discount_scheme_core_fares(Variable):
    value_type = float
    entity = Firm
    label = "Core air fares on Air Discount Scheme trips"
    documentation = "Core fares, before the discount and excluding taxes and charges, on the trips the firm's flights carried in the year for eligible residents and students under the Air Discount Scheme. Read by firm_air_discount_scheme_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.transport.gov.scot/public-transport/air-travel/air-discount-scheme/"

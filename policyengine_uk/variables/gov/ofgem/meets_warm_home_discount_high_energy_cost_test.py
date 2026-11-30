from policyengine_uk.model_api import *


class meets_warm_home_discount_high_energy_cost_test(Variable):
    label = "Warm Home Discount high energy cost test met"
    documentation = "Whether the property meets the Warm Home Discount Core Group 2 high-energy-cost test."
    entity = Household
    definition_period = YEAR
    value_type = bool
    reference = "https://www.gov.uk/government/publications/warm-home-discount-eligibility-statement-england-and-wales/warm-home-discount-eligibility-statement-england-and-wales"

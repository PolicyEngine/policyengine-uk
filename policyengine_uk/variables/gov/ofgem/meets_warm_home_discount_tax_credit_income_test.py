from policyengine_uk.model_api import *


class meets_warm_home_discount_tax_credit_income_test(Variable):
    label = "Warm Home Discount tax credit income test met"
    documentation = "Whether the tax credit award unit meets the Warm Home Discount Core Group 2 income test."
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = "https://www.gov.uk/government/publications/warm-home-discount-eligibility-statement-england-and-wales/warm-home-discount-eligibility-statement-england-and-wales"

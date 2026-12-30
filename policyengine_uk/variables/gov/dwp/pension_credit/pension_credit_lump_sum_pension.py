from policyengine_uk.model_api import *


class pension_credit_lump_sum_pension(Variable):
    label = "Annual unclaimed State Pension under a lump sum election"
    documentation = (
        "For an old State Pension deferred at least 12 months where a lump "
        "sum election is available, enter the annual pension payable under "
        "that election alongside unclaimed_state_pension. Exclude the lump "
        "sum and the forgone increase. Leave at zero otherwise. Enter "
        "separately for each year the election remains available."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/regulation/18"

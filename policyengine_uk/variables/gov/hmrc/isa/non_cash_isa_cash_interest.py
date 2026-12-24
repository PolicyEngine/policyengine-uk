from policyengine_uk.model_api import *


class non_cash_isa_cash_interest(Variable):
    value_type = float
    entity = Person
    label = "Of which ISA interest: cash held in non-cash ISAs"
    documentation = "Annual interest or alternative-finance returns on cash held in stocks-and-shares or innovative-finance ISAs. This is a component of total ISA interest, not an additional market-income amount; supplied totals must include it. An amount carried forward from an earlier year is at most the year's total ISA interest. A reform can apply the final manager charge to it; current law has no such charge."
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    default_value = 0
    uprating = "gov.economic_assumptions.indices.obr.per_capita.savings_income"
    reference = "https://www.legislation.gov.uk/uksi/2026/1018/regulation/15/made"

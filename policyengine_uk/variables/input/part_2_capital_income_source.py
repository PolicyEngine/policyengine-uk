from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_CAPITAL_SCHEDULES


class Part2CapitalIncomeSource(Enum):
    UNSPECIFIED = "Match against reported income"
    OTHER_INVESTMENT_INCOME = "Other investment income"
    MISCELLANEOUS_INCOME = "Miscellaneous income"
    PROPERTY_INCOME = "Property income"
    SAVINGS_INTEREST_INCOME = "Savings interest"
    DIVIDEND_INCOME = "Dividends"


class part_2_capital_income_source(Variable):
    value_type = Enum
    possible_values = Part2CapitalIncomeSource
    default_value = Part2CapitalIncomeSource.UNSPECIFIED
    entity = Person
    definition_period = YEAR
    label = "Source of Part 2 capital income outside private pensions"
    reference = PART_2_CAPITAL_SCHEDULES
    documentation = (
        "When the non-pension receipt comes from a single source, select it "
        "to prevent other income from matching the tag. The model caps the "
        "receipt at the positive amount in that source. For an unspecified "
        "or combined report, it matches the tag against other investment "
        "income (including trusts and settlements), miscellaneous income, "
        "property income, savings interest and dividends in that order."
    )

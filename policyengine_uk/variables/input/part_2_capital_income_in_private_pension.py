from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_CAPITAL_SCHEDULES


class part_2_capital_income_in_private_pension(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    label = "Part 2 capital income within private pension income"
    reference = PART_2_CAPITAL_SCHEDULES
    documentation = (
        "The share of part_2_capital_income that the person also reports in "
        "private_pension_income, such as qualifying FRS PENTYPE 4 or 5 "
        "payments. This tag lets the means tests count each payment once and "
        "apply any Part 2 income disregard to the right share of private "
        "pension income. The formulas cap the share at part_2_capital_income "
        "and positive private_pension_income. The share defaults to nil."
    )

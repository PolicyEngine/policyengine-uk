from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_CAPITAL_SCHEDULES


class part_2_capital_value(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    label = "Value of Part 2 capital"
    reference = PART_2_CAPITAL_SCHEDULES
    documentation = (
        "Total value of the person's capital in Part II of the Pension "
        "Credit capital schedule and Part 2 of the "
        "pension-age Housing Benefit and pensioner Council Tax Reduction "
        "capital schedules. Report each person's share of a jointly held "
        "asset and keep those values out of the ordinary capital inputs. "
        "Use welsh_ctr_equitable_life_capital to identify the share in the "
        "Welsh schedule's additional category. A dataset needs asset valuations to fill "
        "this input. FRS payment amounts alone do not give these values. "
        "This input defaults to nil."
    )

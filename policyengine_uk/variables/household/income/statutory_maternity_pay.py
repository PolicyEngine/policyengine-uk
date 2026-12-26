from policyengine_uk.model_api import *
import datetime
import numpy as np


class statutory_maternity_pay(Variable):
    label = "Statutory maternity pay (enter its weeks too for tax credits)"
    documentation = (
        "Statutory maternity pay received in the tax year. For tax credits, "
        "also enter the number of weeks it was paid for in the year, as "
        "statutory_maternity_pay_weeks: £100 of each week's pay doesn't count "
        "as income. Without the weeks, the tax credit result is an estimate."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

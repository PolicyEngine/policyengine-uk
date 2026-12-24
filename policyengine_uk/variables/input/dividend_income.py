from policyengine_uk.model_api import *


class dividend_income(Variable):
    value_type = float
    entity = Person
    label = "dividend income"
    documentation = (
        "Dividends paid to the person in the year, before any income tax on them. "
        "Do not add the tax credit that came with dividends before 2016-17: "
        "taxable_dividend_income adds it."
    )
    definition_period = YEAR
    reference = "Income Tax (Trading and Other Income) Act 2005 s. 365(1)(b-d)"
    unit = GBP
    quantity_type = FLOW
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"

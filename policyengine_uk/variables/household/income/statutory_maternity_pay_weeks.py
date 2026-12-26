from policyengine_uk.model_api import *


class statutory_maternity_pay_weeks(Variable):
    label = (
        "Weeks of statutory maternity pay in the year (tax credits are an "
        "estimate without them)"
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    unit = "week"
    documentation = (
        "Weeks in the tax year for which statutory maternity pay was paid, up "
        "to 39 for one birth. Count the first six weeks and any paid below the flat rate too. "
        "The tax credit income test leaves out £100 for each week. The "
        "default, -1, means that the weeks are not entered: the result is "
        "then an estimate, which takes every week as paid at the flat rate. "
        "Weeks count for the year they are entered for. They count for a "
        "later year only while the pay is carried forward from the same "
        "year. When entering pay for a later year, enter its weeks too."
    )
    reference = "https://www.legislation.gov.uk/uksi/2002/2006/regulation/4"

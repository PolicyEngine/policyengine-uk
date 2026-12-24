from policyengine_uk.model_api import *


class statutory_paternity_pay_weeks(Variable):
    label = "Weeks of statutory paternity pay in the year"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "week"
    documentation = (
        "Weeks in the tax year for which statutory paternity pay was paid. The "
        "tax credit income test leaves out £100 for each. Enter the number "
        "when it is known. Otherwise the formula assumes every week was at "
        "the flat rate, up to the most weeks one birth allows. That is too "
        "many weeks where some were paid above the flat rate, and too few "
        "where all were paid below it."
    )
    reference = "https://www.legislation.gov.uk/uksi/2002/2006/regulation/4"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.tax_credits.means_test.statutory_parental_pay
        pay = max_(person("statutory_paternity_pay", period), 0)
        return min_(pay / p.weekly_rate, p.maximum_weeks.paternity)

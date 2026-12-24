from policyengine_uk.model_api import *


class statutory_paternity_pay_weeks(Variable):
    label = "Weeks of statutory paternity pay in the year"
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    unit = "week"
    documentation = (
        "Weeks in the tax year for which statutory paternity pay was paid. The "
        "tax credit income test leaves out £100 for each. Enter the number "
        "when it is known. The default, -1, means it is not: "
        "tax_credits_statutory_parental_pay then estimates it. "
        "Weeks carry to later years, as the pay does. When entering pay for "
        "a later year, enter its weeks too, or -1 to have them estimated."
    )
    reference = "https://www.legislation.gov.uk/uksi/2002/2006/regulation/4"

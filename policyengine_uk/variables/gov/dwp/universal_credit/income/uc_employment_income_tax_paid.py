from policyengine_uk.model_api import *


class uc_employment_income_tax_paid(Variable):
    value_type = float
    entity = Person
    label = "Income tax paid in respect of employment for Universal Credit"
    documentation = (
        "Enter the employment income tax paid in the assessment period, "
        "including zero if no tax was paid. In an annual simulation, enter "
        "the total for the assessment periods represented by the model year. "
        "For a year without a reported payment, the model uses its employment "
        "tax estimate for that year."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/55",
    )

    def formula(person, period):
        return person("uc_income_tax_on_earnings", period) - person(
            "uc_income_tax_on_trade", period
        )

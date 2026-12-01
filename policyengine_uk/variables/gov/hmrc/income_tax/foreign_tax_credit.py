from policyengine_uk.model_api import *


class foreign_tax_credit(Variable):
    label = "Allowable foreign tax credit on income"
    documentation = (
        "Supply the foreign tax credit after applying any treaty and "
        "source-specific limits. The model applies the remaining Step 5 "
        "cap in foreign_tax_credit_relief."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2010/8/section/18",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/36",
    ]

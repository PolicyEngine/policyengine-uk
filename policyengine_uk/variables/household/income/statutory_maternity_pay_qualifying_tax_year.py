from policyengine_uk.model_api import *


class statutory_maternity_pay_qualifying_tax_year(Variable):
    label = "Statutory Maternity Pay qualifying tax year"
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/164"
    documentation = "Start year of the tax year containing the statutory lower earnings limit assessment date. Zero uses the payment year."

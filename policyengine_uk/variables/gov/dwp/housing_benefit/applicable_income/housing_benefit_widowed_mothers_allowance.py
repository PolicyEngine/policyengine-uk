from policyengine_uk.model_api import *


class housing_benefit_widowed_mothers_allowance(Variable):
    value_type = float
    entity = Person
    label = "Widowed Mother's Allowance for Housing Benefit"
    definition_period = YEAR
    unit = GBP
    documentation = "Supply the amount under the pre-April 2001 bereavement scheme."
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/37/2021-04-06"

from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import employee_pension_relief


class unused_personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Unused personal allowance"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/23"

    def formula(person, period, parameters):
        # Model net income still includes employee pension relief. Relief
        # at source leaves the income available at Step 3 unchanged.
        income = max_(
            0,
            person("net_income", period)
            - employee_pension_relief(person, period, parameters),
        )
        return max_(
            person("personal_allowance", period) - income,
            0,
        )

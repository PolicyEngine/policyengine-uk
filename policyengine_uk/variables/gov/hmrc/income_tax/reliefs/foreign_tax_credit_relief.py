from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_reductions import earlier_tax_reductions


class foreign_tax_credit_relief(Variable):
    label = "Foreign tax credit applied at Step 6"
    documentation = (
        "Caps the allowable foreign tax credit at the Step 5 tax left "
        "after all other Step 6 reductions."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2007/3/section/27",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/29",
    ]

    def formula(person, period, parameters):
        credit = max_(0, person("foreign_tax_credit", period))
        if not np.any(credit):
            return credit
        income_tax = parameters(period).gov.hmrc.income_tax
        earlier = earlier_tax_reductions(income_tax, "foreign_tax_credit_relief")
        tax_left = max_(
            0, person("income_tax_pre_charges", period) - add(person, period, earlier)
        )
        return min_(credit, tax_left)

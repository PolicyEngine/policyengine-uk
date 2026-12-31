from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.student_income import income_before_reliefs


class student_support_residual_income(Variable):
    value_type = float
    entity = Person
    label = "Residual income for student support"
    documentation = (
        "The total income on which a person is charged to Income Tax (Income "
        "Tax Act 2007 s. 23 Step 1), less relieved pension contributions, as "
        "the Education (Student Support) Regulations 2011 count it for a "
        "student's partner or parents. Trade losses do not come off. "
        "Entered income is treated as for the loan. The law uses the "
        "tax year two before the academic year. If income has since fallen by "
        "15% or more, the student can ask for the current year's to be used. "
        "The model uses the model year's income. "
        "Termination payments below the tax-free limit are not included."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
    )

    def formula(person, period, parameters):
        income = exact_amount(income_before_reliefs(person, period, parameters))
        return max_(
            0, income - exact_amount(person("pension_contributions_relief", period))
        )

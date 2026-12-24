from policyengine_uk.model_api import *


class student_support_residual_income(Variable):
    value_type = float
    entity = Person
    label = "Residual income for student support"
    documentation = (
        "Taxable income less relieved pension contributions, as Student "
        "Finance England counts it for a student's partner. The law uses the "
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
        # Total income is already after net pay contributions, so only the
        # rest of the relieved contributions still has to come off.
        other_pension_relief = person("pension_contributions_relief", period) - person(
            "net_pay_pension_relief", period
        )
        return max_(0, person("total_income", period) - other_pension_relief)

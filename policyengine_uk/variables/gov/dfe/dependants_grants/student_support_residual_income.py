from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class student_support_residual_income(Variable):
    value_type = float
    entity = Person
    label = "Residual income for student support"
    documentation = (
        "The total income on which a person is charged to Income Tax (Income "
        "Tax Act 2007 s. 23 Step 1), less relieved pension contributions, as "
        "the Education (Student Support) Regulations 2011 count it for a "
        "student's partner or parents. Trade losses, this year's or earlier "
        "ones, do not come off. An entered net_income or adjusted_net_income "
        "is not read. The law uses the "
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
        # Add the exact pence that the stored amounts stand for.
        components = exact_amount(
            person("net_income_before_trade_loss_relief", period)
        ) - exact_amount(person("net_pay_pension_relief", period))
        # Total income adds back trade losses brought forward, which come off
        # the components. Where the taxable profit is entered without the
        # profit it comes from, there is no loss to add back.
        losses_brought_forward = np.round(
            max_(0, exact_amount(person("total_income", period)) - components), 2
        )
        # Net pay contributions are already off, so only the rest of the
        # relieved contributions still has to come off.
        other_pension_relief = exact_amount(
            person("pension_contributions_relief", period)
        ) - exact_amount(person("net_pay_pension_relief", period))
        return max_(0, components + losses_brought_forward - other_pension_relief)

from policyengine_uk.model_api import *


class firm_attachment_of_earnings_admin_income(Variable):
    value_type = float
    entity = Firm
    label = (
        "Administrative deductions the firm keeps from attachment of earnings (memo)"
    )
    documentation = (
        "A memo, in no total: what the firm keeps from its employees' pay "
        "towards its costs of operating court attachment of earnings orders "
        "and earnings arrestments. Formula: "
        "firm_attachment_of_earnings_deductions times "
        "gov.moj.attachment_of_earnings.employer_deduction (£1). The money "
        "comes from the employee, not the state, so it is neither support "
        "nor public service income. Council tax, child maintenance and DWP "
        "deductions from earnings are not covered until their rules are "
        "read."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1971/32/section/7"

    def formula(firm, period, parameters):
        amount = parameters(period).gov.moj.attachment_of_earnings.employer_deduction
        return max_(firm("firm_attachment_of_earnings_deductions", period), 0) * amount

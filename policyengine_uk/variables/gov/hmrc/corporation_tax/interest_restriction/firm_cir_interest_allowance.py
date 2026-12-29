from policyengine_uk.model_api import *


class firm_cir_interest_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm interest allowance for the corporate interest restriction"
    documentation = (
        "The interest allowance of the firm, standing for its worldwide group, "
        "for the year: the basic interest allowance plus any aggregate net "
        "tax-interest income (a negative firm_cir_net_tax_interest_expense), "
        "under section 396(1) of TIOPA 2010. It includes neither the £2 million "
        "de minimis amount nor allowance brought forward."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/396",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-finance-manual/cfm99500",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.interest_restriction
        if not p.in_effect:
            return np.zeros(firm.count)
        net_interest_income = max_(
            -firm("firm_cir_net_tax_interest_expense", period), 0
        )
        return firm("firm_cir_basic_interest_allowance", period) + net_interest_income

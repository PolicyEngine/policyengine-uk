from policyengine_uk.model_api import *


class firm_cir_interest_reactivation_cap(Variable):
    value_type = float
    entity = Firm
    label = "Firm interest reactivation cap"
    documentation = (
        "The interest reactivation cap of the firm, standing for its worldwide "
        "group: its interest allowance for the year less its aggregate net "
        "tax-interest expense, or nil if that is negative, under section "
        "373(3) and (4) of TIOPA 2010. Neither the £2 million de minimis "
        "amount nor allowance brought forward adds to it."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/373",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-finance-manual/cfm99500",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.interest_restriction
        if not p.in_effect:
            return np.zeros(firm.count)
        expense = max_(firm("firm_cir_net_tax_interest_expense", period), 0)
        return max_(firm("firm_cir_interest_allowance", period) - expense, 0)

from policyengine_uk.model_api import *


class firm_cir_disallowed_interest(Variable):
    value_type = float
    entity = Firm
    label = "Firm interest disallowed by the corporate interest restriction"
    documentation = (
        "The total disallowed amount of the firm, standing for its worldwide "
        "group: the excess of its aggregate net tax-interest expense over its "
        "interest capacity, under section 373(1) and (2) of TIOPA 2010. The "
        "group's disallowance is all the firm's. The public infrastructure "
        "exemption, which an electing group's qualifying companies use in "
        "place of this test with no de minimis amount, is not modelled "
        "(HMRC CFM95140). 0 before April 2017 and for "
        "firms not liable to corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/373",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/392",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-finance-manual/cfm95140",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.interest_restriction
        if not p.in_effect:
            return np.zeros(firm.count)
        expense = max_(firm("firm_cir_net_tax_interest_expense", period), 0)
        return max_(expense - firm("firm_cir_interest_capacity", period), 0)

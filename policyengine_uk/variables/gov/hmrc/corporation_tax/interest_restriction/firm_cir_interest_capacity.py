from policyengine_uk.model_api import *


class firm_cir_interest_capacity(Variable):
    value_type = float
    entity = Firm
    label = "Firm interest capacity for the corporate interest restriction"
    documentation = (
        "The interest capacity of the firm, standing for its worldwide group, "
        "for the year: its interest allowance plus unused interest allowance "
        "of earlier periods available in the year, or the £2 million de "
        "minimis amount if that is higher, under section 392 of TIOPA 2010. "
        "The firm's year is taken to be 12 months, so the de minimis amount "
        "is not prorated (section 392(3)(b)). 0 before April 2017."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/392",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/393",
        "https://www.gov.uk/hmrc-internal-manuals/corporate-finance-manual/cfm99500",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.interest_restriction
        if not p.in_effect:
            return np.zeros(firm.count)
        allowance = firm("firm_cir_interest_allowance", period) + max_(
            firm("firm_cir_unused_interest_allowance_brought_forward", period), 0
        )
        return max_(allowance, p.de_minimis_amount)

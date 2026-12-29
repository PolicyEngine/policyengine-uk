from policyengine_uk.model_api import *


class firm_cir_basic_interest_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm basic interest allowance for the corporate interest restriction"
    documentation = (
        "The basic interest allowance of the firm, standing for its worldwide "
        "group. Under the fixed ratio method (section 397 of TIOPA 2010), the "
        "lower of 30% of aggregate tax-EBITDA and the fixed ratio debt cap. "
        "Where a group ratio election is in force (section 398), the lower of "
        "the group ratio percentage of aggregate tax-EBITDA and the group "
        "ratio debt cap. Aggregate tax-EBITDA below 0 counts as nil (section "
        "405), and a group ratio percentage below 0 or above 100% counts as "
        "100% (section 399(2)). 0 before April 2017."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/396",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/397",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/398",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/399",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/405",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.interest_restriction
        if not p.in_effect:
            return np.zeros(firm.count)
        ebitda = max_(firm("firm_cir_tax_ebitda", period), 0)
        fixed_ratio = min_(
            p.fixed_ratio * ebitda, firm("firm_cir_fixed_ratio_debt_cap", period)
        )
        percentage = firm("firm_cir_group_ratio_percentage", period)
        cap = p.group_ratio_percentage_cap
        percentage = where((percentage < 0) | (percentage > cap), cap, percentage)
        group_ratio = min_(
            percentage * ebitda, firm("firm_cir_group_ratio_debt_cap", period)
        )
        elected = firm("firm_cir_group_ratio_election", period)
        return max_(where(elected, group_ratio, fixed_ratio), 0)

from policyengine_uk.model_api import *


class firm_cir_reactivated_interest(Variable):
    value_type = float
    entity = Firm
    label = "Firm interest reactivated under the corporate interest restriction"
    documentation = (
        "Tax-interest expense disallowed in earlier periods that is brought "
        "back into account as a deduction this year: the lower of the "
        "disallowed interest brought forward and the interest reactivation "
        "cap, under sections 373(3) to (5), 379 and 380 of TIOPA 2010 and "
        "paragraph 26 of its Schedule 7A. The firm stands for its group, so "
        "the group's reactivation is all allocated to it. It assumes a full "
        "interest restriction return, which section 379(1) requires."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/373",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/379",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/380",
        "https://www.legislation.gov.uk/ukpga/2010/8/schedule/7A/paragraph/26",
    )

    def formula(firm, period, parameters):
        brought_forward = max_(
            firm("firm_cir_disallowed_interest_brought_forward", period), 0
        )
        return min_(brought_forward, firm("firm_cir_interest_reactivation_cap", period))

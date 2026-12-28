from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import reliefs_against_total_profits


class firm_group_relief_for_carried_forward_losses(Variable):
    value_type = float
    entity = Firm
    label = "Firm group relief for carried-forward losses"
    documentation = (
        "Group relief for carried-forward losses under CTA 2010 Part 5A, "
        "from 1 April 2017: "
        "firm_group_relief_for_carried_forward_losses_claimed, floored at "
        "zero and limited to the firm's relevant maximum (the deductions "
        "allowance plus 50% of profits above it, after qualifying "
        "charitable donations and Part 5 group relief) less its own "
        "carried-forward losses used, ring fence losses claimed against "
        "other profits included (ss.188DB, 188DD and 269ZD(3)(j)). It is "
        "not given while the firm's own carried-forward losses are not all "
        "used (s.188CD). Where a claim for ring fence losses does not fit "
        "in the maximum, no room is left for this relief. Whether ring "
        "fence losses open to a claim but left unclaimed also bar it is "
        "unclear: s.188BB(1)(a) does not list ss.303B and 303D, which carry "
        "them forward, but s.188BB(1)(b) names s.303C. The model takes the "
        "first reading and does not bar it."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/188CD",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/188DB",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/188DD",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZD",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return reliefs_against_total_profits(firm, period, parameters, profits)[2]

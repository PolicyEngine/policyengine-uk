"""A firm's taxable total profits outside its ring fence trade."""

from policyengine_core.model_api import add, max_


def profits_after_losses_and_group_relief(firm, period):
    """Profits before losses, less qualifying charitable donations, group
    relief, losses brought forward and ring fence losses claimed against other
    profits, plus tonnage tax profits.

    None of these deductions can reduce ring fence profits, which are not
    included, and none can reduce tonnage tax profits (Finance Act 2000
    Schedule 22 paragraph 3), which are added after them.
    """
    deductions = add(
        firm,
        period,
        [
            "firm_ring_fence_loss_used_against_other_profits",
            "firm_group_relief",
            "firm_losses_used",
            "firm_ring_fence_losses_brought_forward_used_against_other_profits",
            "firm_group_relief_for_carried_forward_losses",
            "firm_charitable_donations_relief",
        ],
    )
    return max_(firm("firm_profits_before_losses", period) - deductions, 0) + firm(
        "firm_tonnage_tax_profits", period
    )

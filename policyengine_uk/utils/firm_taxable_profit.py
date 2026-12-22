"""A firm's taxable total profits outside its ring fence trade."""

from policyengine_core.model_api import add, max_


def profits_after_losses_and_group_relief(firm, period):
    """Profits before losses, less group relief and losses brought forward.

    None of these can reduce ring fence profits, which are not included.
    """
    deductions = add(
        firm,
        period,
        [
            "firm_group_relief",
            "firm_losses_used",
            "firm_group_relief_for_carried_forward_losses",
        ],
    )
    return max_(firm("firm_profits_before_losses", period) - deductions, 0)

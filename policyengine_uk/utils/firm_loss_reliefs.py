"""Donations, group relief and carried-forward losses set against total profits."""

import numpy as np
from policyengine_core.model_api import max_, min_, where


def donations_relief(firm, period, profits):
    """Qualifying charitable donations deducted from ``profits``.

    They come before both kinds of group relief and cannot create a loss (CTA
    2010 s.189(2)-(3)).
    """
    donations = max_(firm("firm_charitable_donations", period), 0)
    return min_(donations, max_(profits, 0))


def group_relief_limit(firm, period, profits):
    """The most Part 5 group relief that ``profits`` outside the ring fence allow.

    Group relief comes after the company's other deductions (CTA 2010
    s.137(4)(b)), and s.137(6) assumes every claim under s.37 is made. So this
    year's ring fence loss comes off first, claimed or not.
    """
    loss = max_(-firm("firm_ring_fence_profits_after_rd_relief", period), 0)
    donations = max_(firm("firm_charitable_donations", period), 0)
    return max_(profits - loss - donations, 0)


def reliefs_against_total_profits(firm, period, parameters, profits):
    """Part 5 group relief, carried-forward losses and Part 5A group relief.

    They are set against ``profits`` less qualifying charitable donations, in
    that order (CTA 2010 s.137(4)-(5)). Donations are relievable against total
    profits, so they reduce the profits the loss restriction is measured on
    (s.269ZF(3) step 2 and s.269ZFA). The function reads no variable that
    depends on the Patent Box deduction, so ``profits`` can be taken before it
    without a cycle. Returns the three amounts.
    """
    p = parameters(period).gov.hmrc.corporation_tax.losses
    claimed = max_(firm("firm_group_relief_claimed", period), 0)
    after_donations = max_(profits - donations_relief(firm, period, profits), 0)
    group_relief = min_(claimed, after_donations)
    group_relief = min_(group_relief, group_relief_limit(firm, period, profits))
    after_group_relief = max_(after_donations - group_relief, 0)
    allowance = p.deductions_allowance * firm("firm_deductions_allowance_share", period)
    relevant_maximum = allowance + p.restriction_rate * max_(
        after_group_relief - allowance, 0
    )
    cap = min_(relevant_maximum, after_group_relief)
    losses = firm("firm_losses_brought_forward", period)
    losses_used = min_(losses, cap)
    if not p.group_relief_for_carried_forward_losses_applies:
        return group_relief, losses_used, np.zeros(firm.count)
    own_fully_used = losses <= losses_used
    room = max_(cap - losses_used, 0)
    claimed_5a = max_(
        firm("firm_group_relief_for_carried_forward_losses_claimed", period), 0
    )
    part_5a = where(own_fully_used, min_(claimed_5a, room), 0)
    return group_relief, losses_used, part_5a

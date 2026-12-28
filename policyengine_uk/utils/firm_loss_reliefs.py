"""Losses, donations and group relief set against total profits, and losses
carried back to earlier years."""

import numpy as np
from policyengine_core.model_api import max_, min_, where


def ring_fence_loss_relief(firm, period, profits):
    """This year's ring fence loss set against ``profits`` outside the ring fence.

    Only on a claim, for the whole loss as far as the profits go (CTA 2010
    s.37(3)(a) and (4)). It comes before donations (s.189(2)) and group relief
    (s.137(4)-(6)).
    """
    claimed = firm("firm_claims_ring_fence_loss_against_other_profits", period)
    loss = max_(-firm("firm_ring_fence_profits_after_rd_relief", period), 0)
    return where(claimed, min_(loss, max_(profits, 0)), 0)


def donations_relief(firm, period, profits):
    """Qualifying charitable donations deducted from ``profits``.

    They come before both kinds of group relief and cannot create a loss (CTA
    2010 s.189(2)-(3)). This year's ring fence loss comes before them.
    """
    profits = profits - ring_fence_loss_relief(firm, period, profits)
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
    """Group relief and carried-forward losses set against ``profits``.

    The order is Part 5 group relief, the company's own carried-forward losses,
    its carried-forward ring fence losses (CTA 2010 s.303C) and Part 5A group
    relief. They come after a claim for this year's ring fence loss and
    qualifying charitable donations (s.137(4)-(5)). Donations are relievable against total
    profits, so they reduce the profits the loss restriction is measured on
    (s.269ZF(3) step 2 and s.269ZFA). The function reads no variable that
    depends on the Patent Box deduction, so ``profits`` can be taken before it
    without a cycle. Returns four amounts: group relief, own losses, Part 5A
    relief and ring fence losses.
    """
    p = parameters(period).gov.hmrc.corporation_tax.losses
    claimed = max_(firm("firm_group_relief_claimed", period), 0)
    after_donations = max_(
        profits
        - ring_fence_loss_relief(firm, period, profits)
        - donations_relief(firm, period, profits),
        0,
    )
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
    room = max_(cap - losses_used, 0)
    ring_fence_p = parameters(period).gov.hmrc.corporation_tax.ring_fence.losses
    if ring_fence_p.relief_against_total_profits_applies:
        # s.303C: only what the trade's own profits leave, inside the same
        # maximum as the other carried-forward losses (s.269ZD(3)(h)).
        unused = max_(
            firm("firm_ring_fence_losses_brought_forward", period)
            - firm("firm_ring_fence_losses_used", period),
            0,
        )
        claimed_303c = max_(
            firm("firm_ring_fence_losses_claimed_against_other_profits", period), 0
        )
        ring_fence_available = min_(claimed_303c, unused)
    else:
        ring_fence_available = np.zeros(firm.count)
    ring_fence_used = min_(ring_fence_available, room)
    if not p.group_relief_for_carried_forward_losses_applies:
        return group_relief, losses_used, np.zeros(firm.count), ring_fence_used
    own_fully_used = losses <= losses_used
    room = max_(room - ring_fence_used, 0)
    claimed_5a = max_(
        firm("firm_group_relief_for_carried_forward_losses_claimed", period), 0
    )
    part_5a = where(own_fully_used, min_(claimed_5a, room), 0)
    return group_relief, losses_used, part_5a, ring_fence_used


def trading_loss_available_to_carry_back(firm, period):
    """The year's trading loss left to carry back (CTA 2010 s.37(3)(b)).

    What is left after relief against the same year's other profits, group
    relief and the loss surrendered for an SME R&D payable credit. Only the
    ordinary trade: a ring fence loss is not in firm_profits_before_losses.
    """
    non_trading_deficit = min_(firm("firm_non_trading_profits", period), 0)
    loss = max_(non_trading_deficit - firm("firm_profits_before_losses", period), 0)
    surrendered = max_(firm("firm_trading_loss_surrendered", period), 0) + firm(
        "firm_rd_surrenderable_loss", period
    )
    return max_(loss - surrendered, 0)


def terminal_loss_set_against_earlier_years(firm, period):
    """The terminal loss used 2 and 3 years before the loss-making year.

    Later years come first (CTA 2010 s.37(4)), so this starts from what the
    ordinary 12-month carry-back leaves.
    """
    left = max_(
        trading_loss_available_to_carry_back(firm, period)
        - firm("firm_trading_loss_carried_back", period),
        0,
    )
    left = where(firm("firm_ceased_trade", period), left, 0)
    two_years = min_(
        left,
        max_(
            firm("firm_terminal_carry_back_profits_available_2_years_before", period), 0
        ),
    )
    three_years = min_(
        left - two_years,
        max_(
            firm("firm_terminal_carry_back_profits_available_3_years_before", period), 0
        ),
    )
    return two_years, three_years


def earlier_year_tax(firm, period, parameters, profits, years_before=1):
    """Corporation tax on ``profits`` at an earlier year's rates and limits."""
    # Read inside the financial year, which starts on 1 April: parameters
    # before 2015 are not annualised, so 1 January 2014 has no value.
    earlier_year = period.start.year - years_before
    p = parameters(f"{earlier_year}-04-30").gov.hmrc.corporation_tax
    main_rate_tax = p.main_rate * profits
    if not p.small_profits_rate_applies:
        return main_rate_tax
    associates = firm("firm_n_associated_companies", period)
    lower = p.marginal_relief.lower_limit / (1 + associates)
    upper = p.marginal_relief.upper_limit / (1 + associates)
    marginal_relief = p.marginal_relief.fraction * max_(upper - profits, 0)
    excluded = firm("firm_small_profits_rate_excluded", period)
    return where(
        excluded,
        main_rate_tax,
        where(
            profits <= lower,
            p.small_profits_rate * profits,
            main_rate_tax - marginal_relief,
        ),
    )
